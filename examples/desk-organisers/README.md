# Encajia: modular desk organisers

> Quiero crear una marca de organizadores modulares para escritorios y venderlos por Internet.
>
> *(I want to create a brand of modular desk organisers and sell them online.)*

![The shop: a drawing of the parts, the price and the table where a set is composed](pictures/shop.png)

**What the company decided.** The customer finally holds a part, so the main work is an editable model, not a web page. OpenSCAD won over FreeCAD (not
installed there), laser-cut wood (its plans could not be checked) and a web page alone (it does not show that the parts fit). Three people were hired: product design,
brand and shop operations. Four of the staff did the market, the business, the launch and the page. The Director reopened the plan once, because the drafts contradicted each other.

**The business in five lines.** First customer: somebody in Spain who works from home and pays for it. Alternatives by name, with prices. A set costs 9-17 € in five
parts and would sell for 24 €: a tight margin, and every figure is marked as an assumption. First channel: showing the sample to twenty people in 14 days, and going on
only with five reservations. A guide covers packing, shipping, returns within 14 days and the data that a seller must show.

**What it made**

- `bandeja.scad`, `vaso.scad`, `llave.scad`, `galga.scad`: tray, cup, the loose key that joins them, and a gauge to try the clearance before printing a
  set. Their STL files come from the real program.
- `tienda.html`: a page to compose a set and see its price, for a computer and a phone. It charges nothing and stores nothing.
- `logo.svg`, `costes.csv` and `guia-operacion.md`: brand, costs and operation.

| Tray | Cup | Key |
| --- | --- | --- |
| ![The tray with its slots](pictures/tray.png) | ![The cup with its slots](pictures/cup.png) | ![The key with its two dovetails](pictures/key.png) |

**How it was judged.** All 17 steps passed at the first look, but the appearance was scored 2 of 5. In the second look the costs were refused, because they gave no ranges
nor said which figures were assumptions. After two corrections it was accepted, with 3 in function, appearance and experience. [All the records](evaluation.md)

**What is missing.** Nobody has printed a part, so the real fit is unknown. The set cannot be lifted joined. The cost table and the guide still give different
ranges, and the page draws the cup with a round mouth while the model has a square one: the evaluator says so. The name was not
checked. Product safety, taxes and contracts need professionals.

Open `product/tienda.html` in a browser, or the `.scad` files in OpenSCAD.
