# Design note

## Mathematical mapping

For A and B in 2x2 form:

C11 = A11*B11 + A12*B21
C12 = A11*B12 + A12*B22
C21 = A21*B11 + A22*B21
C22 = A21*B12 + A22*B22

## Datapath

There are eight multiplier components and four adder components. The four dot-product lanes are independent and operate combinationally in parallel.

## Width

For the chosen demonstration inputs (0..15), each product is in 0..225 and each sum is in 0..450. A 9-bit unsigned output is sufficient because 2^9 - 1 = 511.

The circuit uses 9-bit arithmetic ports to keep multiplier and adder widths consistent in Logisim Evolution.

## What is not implemented yet

- Clocked operand forwarding between neighbouring PEs
- Partial-sum register chain
- FSM sequencer
- RAM/ROM-based matrix loading
- Instruction decoding
- Automatic START/DONE control

These are legitimate next-stage modifications needed to turn the parallel baseline into a clocked systolic accelerator.
