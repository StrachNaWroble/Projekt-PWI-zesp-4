# Rubik's Cube Solver - PWI Project (Team 4)
The objective of this project is a program that solves the Rubik's Cube.

# User Guide

## 1. Prerequisites
- Linux OS
- Python 3.x with libraries: `tkinter`, `matplotlib`, `argparse`
- G++ compiler
- Doxygen (optional, for documentation)

## 2. Installation and Compilation (Setup)
After downloading/cloning the repository, run the configuration script to compile the C++ solver and generate the required heuristic tables (this may take a few minutes).

```bash
./setup.sh
```

## 3. Running the Program
The main entry point is the `main.py` script in the root directory.

### Command Line Interface (CLI) Mode
The fastest way to test. Requires manually entering the facelet colors.
```bash
python3 main.py --terminal
```
The program will prompt for the state of all 6 faces (U, D, F, B, L, R). Input format: a string of 9 characters (e.g., `WWWWWWWWW`) for each face.
Allowed colors: `W` (White), `Y` (Yellow), `B` (Blue), `G` (Green), `R` (Red), `O` (Orange).

### Graphical User Interface (GUI) Mode
Launches a window with a grid to click and select colors.
```bash
python3 main.py
```

## 4. Test Case Generation
The `src_cpp` directory contains a tool for generating more complex, valid cube states.
*(The project must be compiled beforehand)*

Compiling and running the generator:
```bash
g++ -Isrc_cpp/include src_cpp/gen_test_case.cpp src_cpp/cube.o -o gen_test_case
./gen_test_case
```

## 5. Documentation
Technical code documentation is generated using Doxygen.
```bash
doxygen Doxyfile
cd documentation/latex && make
```
Output PDF file: `documentation/latex/refman.pdf`

## 6. Move Notation
A detailed description of the move notation (what symbols `F`, `R'`, `U2`, etc. mean) can be found in:
[RUCHY.md](RUCHY.md)

---

# Project Architecture Overview
1) **Data Input (Python):**
The user enters the initial state of the cube on an interactive grid. The program validates the input (including checking the count of tiles per color). Once approved, an input `.txt` file containing a digital representation of the cube layout is generated.

2) **Algorithmic Engine (C++):**
The program loads the generated file, processes the data, and runs the IDA* solving algorithm. The sequence of solution moves is written to a separate `.txt` output file.

3) **Solution Visualization (Python):**
The program parses the move list from the output file and presents step-by-step instructions for solving the cube to the user.

Additionally, for steps (1) and (3): support for input and output via standard streams (stdin / stdout).

# Team Information
Team 4, Supervisor: Piotr Ostropolski-Nalewaja
Members: 359949 359409 351683 361008 360678 331060 [Python and C++]

### Repository Structure
```text
/Projekt-PWI-zesp-4
│
├── main.py                 # Main orchestrator script (launches CLI/GUI and Solver)
├── setup.sh                # Setup script (C++ compilation and heuristic table generation)
├── README.md               # Project documentation
├── Doxyfile                # Doxygen configuration
├── Refman.pdf              # Documentation  
│
├── /data                   # Data exchange directory (temporary files)
│   ├── cube_state.txt      # Cube state (Input for C++)
│   ├── solution_steps.txt  # Solution steps (Output from C++)
│   └── *.txt               # Generated heuristic pattern databases
│
├── /src_cpp                # C++ source code (IDA* Solver)
│   ├── main.cpp            # (C1) Loads data, executes solver
│   ├── cube.cpp / .h       # (C1) Cube state logic and moves
│   ├── ida_star.cpp / .h   # (C2) IDA* algorithm
│   ├── gen_test_case.cpp   # Test cube state generator
│   └── *.sh scripts        # Compilation scripts (called by setup.sh)
│
├── /src_py                 # Python source code (GUI/CLI)
│   ├── input_gui.py        # (P1) Data entry window
│   ├── vis_gui.py          # (P2) 3D Visualization (Matplotlib)
│   └── cli_handler.py      # (P3) Terminal CLI handler
│
└── /documentation          # Doxygen-generated documentation
```
