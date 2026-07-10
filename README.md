# TPU-Inspired AI Matrix Multiplication Accelerator

A digital hardware implementation of optimized matrix multiplication architectures developed in [Logisim Evolution](https://github.com/logisim-evolution/). Created as a freshman Computer Science project, this work explores hardware acceleration techniques used in modern AI processors through **matrix tiling** and **TPU-inspired systolic arrays**.

The project demonstrates how architectural optimizations can improve matrix multiplication performance while introducing the principles behind modern AI hardware accelerators.

---

## Features

- Matrix multiplication implemented completely in digital logic
- Tiled matrix multiplication architecture
- TPU-inspired systolic array architecture
- Instruction RAM driven execution
- RAM-based matrix storage
- Automated matrix encoding using Excel tools
- Instruction generation for configurable memory locations

---

## Architectures

### 1. Tiled Matrix Multiplier

Implements matrix multiplication using **tiling**, allowing larger matrices to be broken into smaller blocks that are processed independently. This improves locality of computation and models optimization techniques used in high-performance computing.

**Circuit**

```
MMULT_TILING.circ
```

---

### 2. TPU-Inspired Systolic Matrix Multiplier

Implements a **systolic array** architecture similar to those found in Tensor Processing Units (TPUs). Processing elements pass data rhythmically through the array, enabling highly parallel matrix multiplication with improved throughput.

**Circuit**

```
MMULT_SYSTOLIC.circ
```

---

# Screenshots

## Complete Circuit

The complete architecture of the matrix multiplication accelerator, including the controller, instruction memory, RAM modules, and computation units.



## Processing Element (PE)

The fundamental computation unit responsible for performing the multiply-accumulate (MAC) operation inside the systolic array.





## TPU-Inspired Systolic Array

The complete systolic array consisting of interconnected Processing Elements (PEs) that perform matrix multiplication in parallel.




## Output

Example output showing the resulting matrix stored in **Matrix C RAM** after execution.


---

## Project Structure

```
.
├── MMULT_TILING.circ
├── MMULT_SYSTOLIC.circ
│
├── DOCS/
│   ├── complete_circuit.png
│   ├── PE.png
│   ├── systolic.png
│   └── output.png
│
├── EXCEL_SHEETS/
│   ├── MATRIX_CONVERTER.xlsx
│   └── INSTRUCTION_RAM_GENERATOR.xlsx
│
└── README.md
```

---

# Requirements

- [Logisim Evolution](https://github.com/logisim-evolution/)
- Microsoft Excel (or compatible spreadsheet software)

---

# Getting Started

## 1. Install Logisim Evolution

Install [Logisim Evolution](https://github.com/logisim-evolution/) on your computer.

## 2. Clone the Repository

```bash
git clone https://github.com/<your-username>/tpu-inspired-ai-matrix-accelerator.git
```

Open either circuit in Logisim Evolution.

---

# How to Use

### Step 1 — Prepare Input Matrices

Open:

```
EXCEL_SHEETS/MATRIX_CONVERTER.xlsx
```

Enter the matrices you wish to multiply.

The spreadsheet automatically converts the matrices into the RAM format required by the Logisim circuits.

---

### Step 2 — Load Matrix Data

Copy the generated values from the spreadsheet and paste them into the corresponding Matrix RAMs within the circuit.

---

### Step 3 — Generate Instructions

Open:

```
EXCEL_SHEETS/INSTRUCTION_RAM_GENERATOR.xlsx
```

Provide:

- Base address of Matrix A
- Base address of Matrix B
- Base address where Matrix C will be stored

The spreadsheet automatically generates the Instruction RAM contents.

---

### Step 4 — Load Instruction RAM

Copy the generated instructions into the Instruction RAM (IR) inside the Logisim circuit.

---

### Step 5 — Execute

Enable:

```
Simulate
→ Ticks Enabled

and

Simulate
→ Auto Tick Enabled
```

(or enable Auto Tick Frequency)

The processor will execute the instructions automatically.

---

### Step 6 — View Results

The resulting matrix can be observed in **Matrix C RAM** after execution completes.

---

# Educational Concepts Demonstrated

- Matrix multiplication hardware
- Digital system design
- Computer architecture
- Processing elements
- Systolic arrays
- Memory addressing
- Instruction-driven execution
- Hardware acceleration
- AI accelerator fundamentals

---


# Future Improvements

- Support for arbitrary matrix dimensions
- Larger systolic arrays
- Pipeline optimization
- Cache-aware memory architecture


---

# Author

**Hassaan Khan**

Computer Science Student at IBA Karachi

---

## License

This project is released for educational and research purposes.
