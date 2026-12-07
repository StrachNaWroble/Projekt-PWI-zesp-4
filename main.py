# @file main.py
# @brief Główny skrypt orkiestrujący działanie aplikacji.
# @details Odpowiada za wybór trybu wprowadzania danych (CLI/GUI),
#          uruchomienie solvera C++ oraz wizualizację wyników.

import argparse
import sys
import os
import subprocess
import threading
import time
from pathlib import Path
import shutil
import tkinter as tk

# Ustawienie ścieżki bazowej (katalog projektu)
BASE_DIR = Path(__file__).resolve().parent

# Dodanie src_py do sys.path, aby importy działały
sys.path.append(str(BASE_DIR / "src_py"))

try:
    from cli_handler import SolverCLI, DATA_DIR, INPUT_FILE, OUTPUT_FILE
    import input_gui
except ImportError as e:
    print(f"Błąd krytyczny: Nie można zaimportować modułów z src_py. {e}")
    sys.exit(1)

CPP_EXEC = BASE_DIR / "src_cpp" / "main"
GUI_SCRIPT = BASE_DIR / "src_py" / "vis_gui.py"

DEFAULT_SOLVER_TIMEOUT = 30.0
DEFAULT_LOAD_TIMEOUT = 120.0
DEFAULT_GUI_TIMEOUT = 0.0


def _terminate_process(proc):
    """Gracefully terminates a subprocess, falling back to kill if needed."""
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=2.0)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def _cleanup_output_file():
    """Removes partial or stale solver output file on failure/timeout."""
    try:
        if OUTPUT_FILE.exists():
            OUTPUT_FILE.unlink()
    except OSError:
        pass


##
# @brief Uruchamia solver napisany w C++.
# @details Wywołuje plik wykonywalny przekazując stan kostki przez stdin i zapisując wynik do stdout.
#          Ustawia katalog roboczy na src_cpp, aby solver poprawnie znalazł heurystyki w ../data.
#          Obsługuje oddzielne limity czasu na wczytanie heurystyk oraz samo rozwiązywanie kostki.
# @param solver_timeout Limit czasu rozwiązywania w sekundach (<= 0 wyłącza limit).
# @param load_timeout Limit czasu wczytywania heurystyk w sekundach (<= 0 wyłącza limit).
# @return True jeśli solver zakończył się sukcesem, False w przeciwnym razie.
def run_cpp_solver(solver_timeout=DEFAULT_SOLVER_TIMEOUT, load_timeout=DEFAULT_LOAD_TIMEOUT):
    """Runs the C++ solver executable with heuristic-loading and solving timeouts."""
    # Sprawdzenie pliku wykonywalnego
    if not CPP_EXEC.exists():
        print(f"Błąd: Nie znaleziono pliku wykonywalnego C++ w {CPP_EXEC}")
        print("Proszę uruchomić skrypt konfiguracyjny w głównym katalogu:")
        print("  ./setup.sh")
        return False

    # Sprawdzenie heurystyk
    heuristics = ["eph.txt", "eoh.txt", "cph.txt"]
    missing_heuristics = [h for h in heuristics if not (DATA_DIR / h).exists()]
    
    if missing_heuristics:
        print(f"Błąd: Brakuje plików heurystyk: {', '.join(missing_heuristics)}")
        print("Proszę uruchomić skrypt konfiguracyjny, aby je wygenerować:")
        print("  ./setup.sh")
        return False
    
    if not INPUT_FILE.exists():
        print(f"Błąd: Nie znaleziono pliku ze stanem kostki {INPUT_FILE}")
        return False
        
    print(f"\nUruchamianie solvera: {CPP_EXEC} < {INPUT_FILE} > {OUTPUT_FILE}")
    if solver_timeout and solver_timeout > 0:
        print(f"Limit czasu rozwiązywania: {solver_timeout} s")

    proc = None
    reader_thread = None
    solving_started = threading.Event()
    effective_load_timeout = load_timeout if (load_timeout and load_timeout > 0) else None
    effective_solve_timeout = solver_timeout if (solver_timeout and solver_timeout > 0) else None

    try:
        # Kod w C++ oczekuje uruchomienia z katalogu src_cpp, aby ścieżki ../data/ działały
        # Przekazujemy cube_state.txt jako stdin, solution_steps.txt jako stdout
        with open(INPUT_FILE, 'r') as stdin_f, open(OUTPUT_FILE, 'w') as stdout_f:
            proc = subprocess.Popen(
                [str(CPP_EXEC)],
                cwd=CPP_EXEC.parent, # Ustawiamy CWD na src_cpp
                stdin=stdin_f,
                stdout=stdout_f,
                stderr=subprocess.PIPE,
                text=True,
                errors="replace",
                bufsize=1,
            )

            def _monitor_stderr():
                try:
                    for line in iter(proc.stderr.readline, ""):
                        sys.stderr.write(line)
                        sys.stderr.flush()
                        if "Udane wczytanie stanu kostki" in line:
                            solving_started.set()
                finally:
                    if proc.stderr:
                        proc.stderr.close()

            reader_thread = threading.Thread(target=_monitor_stderr, daemon=True)
            reader_thread.start()

            # Etap 1: Oczekiwanie na wczytanie heurystyk i stanu kostki
            load_deadline = (
                time.monotonic() + effective_load_timeout
                if effective_load_timeout is not None
                else None
            )
            while proc.poll() is None and not solving_started.is_set():
                if load_deadline is not None and time.monotonic() >= load_deadline:
                    _terminate_process(proc)
                    print(f"Błąd: Przekroczono limit czasu wczytywania heurystyk ({load_timeout} s).")
                    _cleanup_output_file()
                    return False
                solving_started.wait(timeout=0.1)

            # Etap 2: Oczekiwanie na zakończenie rozwiązywania z właściwym limitem czasu
            if proc.poll() is None:
                try:
                    proc.wait(timeout=effective_solve_timeout)
                except subprocess.TimeoutExpired:
                    _terminate_process(proc)
                    print(
                        f"Błąd: Przekroczono limit czasu rozwiązywania ({solver_timeout} s). "
                        "Stan kostki może być nierozwiązywalny lub zbyt złożony."
                    )
                    _cleanup_output_file()
                    return False

            if reader_thread is not None:
                reader_thread.join(timeout=2.0)

            if proc.returncode != 0:
                print(f"Solver zakończył działanie z kodem błędu {proc.returncode}")
                _cleanup_output_file()
                return False

        return True
    except KeyboardInterrupt:
        if proc is not None:
            _terminate_process(proc)
        _cleanup_output_file()
        print("\nPrzerwano działanie solvera przez użytkownika.")
        return False
    except OSError as e:
        print(f"Wykonanie nie powiodło się: {e}")
        _cleanup_output_file()
        return False

##
# @brief Uruchamia wizualizację rozwiązania.
# @details Kopiuje wynik solvera do pliku test.txt (wymagane przez vis_gui.py)
#          i uruchamia skrypt wizualizacji.
# @param gui_timeout Opcjonalny limit czasu działania wizualizacji w sekundach (<= 0 wyłącza limit).
def run_gui(gui_timeout=DEFAULT_GUI_TIMEOUT):
    """Runs the visualization GUI."""
    print(f"\nUruchamianie wizualizacji...")
    if not GUI_SCRIPT.exists():
        print(f"Błąd: Nie znaleziono skryptu GUI w {GUI_SCRIPT}")
        return

    try:
        # Workaround dla vis_gui.py, który szuka 'test.txt' w CWD (teraz root)
        if OUTPUT_FILE.exists():
            shutil.copy(str(OUTPUT_FILE), "test.txt")
        else:
            print(f"Ostrzeżenie: Nie znaleziono pliku z rozwiązaniem {OUTPUT_FILE}. Wizualizacja może się nie udać.")
    except Exception as e:
        print(f"Nie udało się skopiować rozwiązania do test.txt: {e}")

    effective_gui_timeout = gui_timeout if (gui_timeout and gui_timeout > 0) else None
    try:
        # Upewniamy się, że PYTHONPATH zawiera src_py dla subprocessa
        env = os.environ.copy()
        env["PYTHONPATH"] = str(BASE_DIR / "src_py") + ":" + env.get("PYTHONPATH", "")
        subprocess.run(
            [sys.executable, str(GUI_SCRIPT)],
            check=True,
            env=env,
            timeout=effective_gui_timeout,
        )
    except subprocess.TimeoutExpired:
        print(f"Błąd: Przekroczono limit czasu działania wizualizacji ({gui_timeout} s).")
    except Exception as e:
        print(f"Nie udało się uruchomić GUI: {e}")

##
# @brief Główna funkcja programu.
# @details Parsuje argumenty wiersza poleceń, steruje przepływem danych
#          między modułami inputu, solvera i wizualizacji.
def main():
    parser = argparse.ArgumentParser(description="Rubik's Cube Solver Orchestrator")
    parser.add_argument('--terminal', "-t", action='store_true', help="Use terminal input mode")
    parser.add_argument(
        '--timeout',
        type=float,
        default=DEFAULT_SOLVER_TIMEOUT,
        help=f"Solver timeout in seconds after heuristics are loaded (0 to disable, default: {DEFAULT_SOLVER_TIMEOUT})",
    )
    parser.add_argument(
        '--load-timeout',
        type=float,
        default=DEFAULT_LOAD_TIMEOUT,
        help=f"Heuristic loading timeout in seconds (0 to disable, default: {DEFAULT_LOAD_TIMEOUT})",
    )
    parser.add_argument(
        '--gui-timeout',
        type=float,
        default=DEFAULT_GUI_TIMEOUT,
        help=f"Visualization GUI timeout in seconds (0 to disable, default: {DEFAULT_GUI_TIMEOUT})",
    )

    args = parser.parse_args()

    if args.timeout < 0 or args.load_timeout < 0 or args.gui_timeout < 0:
        parser.error("Wartości timeout muszą być nieujemne (>= 0).")
    
    cube_state_ready = False
    
    if args.terminal:
        cli = SolverCLI(timeout_sec=args.timeout)
        print("Uruchamianie trybu terminalowego...")
        # cli.run() executes the input loop and saves to file
        cli.run()
        if INPUT_FILE.exists():
            cube_state_ready = True
    else:
        print("Uruchamianie trybu graficznego (GUI)...")
        try:
            root = tk.Tk()
            root.minsize(600, 500)
            app = input_gui.InputGUI(root)
            root.mainloop()
            
            gui_output = Path.cwd() / "cube_input.txt"
            
            if gui_output.exists():
                print(f"GUI zamknięte. Przenoszenie {gui_output} do {INPUT_FILE}...")
                DATA_DIR.mkdir(exist_ok=True)
                shutil.move(str(gui_output), str(INPUT_FILE))
                cube_state_ready = True
            else:
                print("GUI zamknięte, ale nie znaleziono pliku wyjściowego (może anulowano?).")
                
        except Exception as e:
            print(f"Błąd uruchamiania GUI: {e}")
            print("Zalecane użycie trybu --terminal.")
        
    if cube_state_ready:
        if run_cpp_solver(solver_timeout=args.timeout, load_timeout=args.load_timeout):
            print("Rozwiązanie wygenerowane.")
            run_gui(gui_timeout=args.gui_timeout)
        else:
            print("Pomijanie wizualizacji z powodu błędu solvera.")

if __name__ == "__main__":
    main()
