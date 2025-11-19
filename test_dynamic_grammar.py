import mistune

# Test 1: Basic dynamic grammar engine functionality
print("Test 1: Basic dynamic grammar engine functionality")
print("=" * 50)

md = mistune.create_markdown(dynamic_grammar=True)
result = md("Hello **world**!")
print("Basic Markdown parsing:")
print(result)
print()

# Test 2: Math syntax with metadata
print("Test 2: Math syntax with metadata")
print("=" * 50)

math_text = """
---
type: math
---

This is a mathematical document. Here's an inline formula: $E=mc²$.

And here's a block formula:

$$
f(x) = \int_{-∞}^∞ e^{-x²} dx
$$
"""

md_math = mistune.create_markdown(dynamic_grammar=True)
result_math = md_math(math_text)
print("Math parsing result:")
print(result_math)
print()

# Test 3: Flowchart syntax
print("Test 3: Flowchart syntax")
print("=" * 50)

flowchart_text = """
```flowchart
graph TD;
    A-->B;
    A-->C;
    B-->D;
    C-->D;
```
"""

md_flowchart = mistune.create_markdown(dynamic_grammar=True)
result_flowchart = md_flowchart(flowchart_text)
print("Flowchart parsing result:")
print(result_flowchart)
print()

# Test 4: Combined functionality
print("Test 4: Combined functionality")
print("=" * 50)

combined_text = """
---
type: math
title: Physics Concepts
---

# Relativity Theory

The famous energy-mass equivalence formula is $E=mc²$.

## Derivation

The full formula from special relativity is:

$$
E² = (mc²)² + (pc)²
$$

Where:
- $E$ is the total energy
- $m$ is the rest mass
- $c$ is the speed of light
- $p$ is the momentum

## Flowchart of Relativity

```flowchart
graph TD;
    A[Special Relativity]-->B[Energy-Mass Equivalence];
    A-->C[Time Dilation];
    A-->D[Length Contraction];
    B-->E[E=mc²];
```
"""

md_combined = mistune.create_markdown(dynamic_grammar=True)
result_combined = md_combined(combined_text)
print("Combined parsing result:")
print(result_combined)
