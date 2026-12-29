# A conceptual house of 120 m² on two floors

> Quiero diseñar conceptualmente una vivienda moderna de 120 metros cuadrados con dos plantas.
>
> *(I want a conceptual design of a modern house of 120 square metres on two floors.)*

![Ground floor plan with dimensions, furniture, doors, stairs and a table of areas](pictures/ground-floor.png)

**What the company decided.** An architectural designer, a model maker and a technical reviewer were hired for this project. OpenSCAD with SVG
plans won over FreeCAD, which suits a real project better but was not installed and could not have been checked here. Living room, kitchen and
bedrooms face south; the wet rooms are stacked on the north side. The Director reopened the plan once, because the plans did not state where the
windows were.

**What it made**

- `maqueta-vivienda.scad` and `maqueta-interior.scad`: two parametric models, at 1:100, with their STL files.
- `planta-baja.svg`, `planta-alta.svg` and `seccion.svg`: both floors and a section with the summer and winter sun.
- `cuadro-superficies.csv` and `memoria-concepto.md`: every area with its calculation, and a report that marks each assumption.

| The model | From above, without its roof |
| --- | --- |
| ![The outside of the house](pictures/model.png) | ![Both floors, open](pictures/inside.png) |

**How it was judged.** The first look scored the appearance 2 of 5: from above, the doors and the stairs were hard to see. The correction was then held
back by a mistake of our own checker, which treated a camera message of OpenSCAD as an error. With that fixed, the same files were
inspected again: six of six measurements passed, and the scores were function 4, appearance 3, experience 3. [All the records](evaluation.md)

**What is missing.** It is a concept: it is no use for building or for a permit, and a licensed architect has to check rules, structure and installations.
The 120 m² are gross area; the usable area is 97 m². The plans are drawings, checked for structure and by eye, and not a BIM model. Two bedrooms
are only 2.45 m wide.

Open the `.scad` files with [OpenSCAD](https://openscad.org) and the plans with any browser.
