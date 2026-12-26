"""A receipt of another shop with net prices: the lines read from it add up to what was paid, to the cent."""
from helper import begin, done, ok
from filament_tool import invoice

begin()
de = lambda c: f"{c // 100},{c % 100:02d}"


def read(net, ship, total):
    rows = [x for n, c in enumerate(net, 1) for x in (f"{n} ART{n:03d}X Filament {n}", f"1 {de(c)} € {de(c)} €")]
    rows += [f"{len(net) + 1} VERSAND Versandkosten", f"1 {de(ship)} € {de(ship)} €"] if ship else []
    return invoice.guess("\n".join(["Laden GmbH | Weg 1 | 12345 Ort", "Rechnungsdatum: 20.12.2026", *rows,
                                    f"Nettobetrag {de(sum(net) + ship)} €", f"Gesamtbetrag {de(total)} €"]))


for net, ship, total in (([1001, 1001, 1001], 0, 3574), ([1500, 1500, 1500, 1500], 420, 7640), ([840, 1680], 499, 3593)):
    g = read(net, ship, total)
    got = [round(i["total"] * 100) for i in g["items"]]
    ok(f"{net} + {ship}: the sum paid", len(got) == len(net) and sum(got) + round((g["shipping"] or 0) * 100) == total, (got, g["shipping"], total))
    ok("no line is more than two cents off its share", all(abs(a - n * total / (sum(net) + ship)) < 2 for a, n in zip(got, net)), got)
done()
