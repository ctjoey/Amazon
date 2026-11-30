"""Big national brands, left out of search results (owner's choice, 2026-11-30: "I'm using this
to get in the door"). Big brands almost always lock out new sellers, so they waste time at the
start. A product Amazon already says you CAN sell is kept even if it's a big brand.

Add names here as they come up (lowercase is fine; matching ignores case and punctuation).
"""

from __future__ import annotations

import re

BIG_BRANDS = """
3m, scotch, post-it, command, filtrete, nexcare
milwaukee, dewalt, makita, bosch, stanley, black+decker, black & decker, craftsman, ryobi,
ridgid, porter-cable, metabo, metabo hpt, hitachi, festool, kobalt, husky, klein tools, irwin,
channellock, knipex, wera, wiha, snap-on, gearwrench, crescent, estwing, vaughan, empire,
lincoln electric, hobart, miller, kreg, rockler, jorgensen, bessey, dremel, worx, greenworks,
ego, toro, honda, briggs & stratton, husqvarna, stihl, echo, sun joe
honeywell, honeywell home, resideo, eaton, siemens, square d, schneider electric, leviton, lutron,
ge, general electric, philips, signify, cree, feit electric, sylvania, ledvance, intermatic,
legrand, pass & seymour, hubbell, southwire, gardner bender, ideal, fluke, kidde, first alert,
ring, nest, google, amazon, amazon basics, blink, arlo, wyze, schlage, kwikset, master lock,
yale, august, defiant
rust-oleum, wd-40, gorilla, loctite, dap, liquid nails, gorilla glue, duck, duck brand,
flex seal, great stuff, minwax, behr, valspar, sherwin-williams, kilz, zinsser
moen, delta, kohler, pfister, american standard, fluidmaster, sharkbite, waterpik, brita, pur,
culligan, a.o. smith, rheem, carrier, trane, lennox, goodman, emerson, white-rodgers
avery, sharpie, bic, pilot, paper mate, papermate, expo, uni-ball, uniball, pentel, zebra,
swingline, bostitch, fellowes, smead, pendaflex, esselte, five star, mead, hammermill,
brother, hp, canon, epson, xerox, lexmark, dymo, rolodex, quartet, at-a-glance
cricut, silhouette, crayola, elmer's, mod podge, plaid, singer, janome, faber-castell,
prismacolor, liquitex, winsor & newton, sakura, fiskars, x-acto, sizzix, we r memory keepers
coleman, yeti, hydro flask, igloo, rubbermaid, contigo, camelbak, thermos, rapala, berkley,
shakespeare, penn, ugly stik, abu garcia, zebco, plano, bushnell, garmin, leupold, vortex,
nike, adidas, under armour, wilson, spalding, rawlings, bowflex, nordictrack, columbia,
the north face, oakley, victorinox, gerber, leatherman, benchmade, buck, kershaw, maglite,
streamlight, energizer, duracell, rayovac, anker, black diamond, osprey, kelty, therm-a-rest
purina, purina pro plan, blue buffalo, hill's, hill's science diet, royal canin, pedigree,
iams, greenies, milk-bone, kong, nylabone, frontline, seresto, advantage, nexgard, arm & hammer,
tetra, api, fluval, aqueon, marineland, kaytee, oxbow, tidy cats, fresh step, nature's miracle
chemical guys, armor all, meguiar's, turtle wax, mobil 1, castrol, pennzoil, valvoline, rain-x,
noco, michelin, fram, k&n, acdelco, motorcraft, mopar, lucas oil, stp, bosch automotive, denso,
champion, ngk, autolite, monroe, moog, prestone, zerex, weathertech, husky liners, thule
keurig, cuisinart, kitchenaid, hamilton beach, oxo, ninja, instant pot, lodge, pyrex, ziploc,
glad, hefty, clorox, lysol, dawn, tide, bounty, charmin, scott, kleenex, apple, samsung,
logitech, sony, lg, jbl, bose
"""


def _norm(name) -> str:
    return re.sub(r"[^a-z0-9+&]", "", str(name or "").lower())


_SET = {_norm(b) for b in re.split(r"[,\n]", BIG_BRANDS) if b.strip()}


_SUFFIXES = ("tool", "tools", "company", "co", "inc", "brand", "brands", "home", "products")


def is_big_brand(brand) -> bool:
    """True for a big brand. Matches the whole brand name (so "Echo Valley" isn't "ECHO"),
    allowing a company word after it ("Milwaukee Tool", "3M Company")."""
    words = re.findall(r"[a-z0-9+&'.-]+", str(brand or "").lower())
    while words and words[-1].strip(".") in _SUFFIXES and len(words) > 1:
        if _norm(" ".join(words)) in _SET:
            return True
        words = words[:-1]
    return bool(words) and _norm(" ".join(words)) in _SET
