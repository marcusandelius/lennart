"""Djurens namn på svenska och engelska, och hur farliga de anses vara för nötförrådet.

Modellen (YOLOv8 tränad på Open Images) svarar med engelska klassnamn som "Magpie". Här
översätts de för loggen, incidentrapporterna och rutorna på lennart.cam. Klasser som saknas
får gruppens namn ("fågel", "djur").

Hotnivån är ett skämt i incidentrapporterna, inte en bedömning av djuren.
"""

# klass: (svenska, en/ett, engelska, hotnivå)
# Hotnivåer: "lag", "mattlig", "forhojd", "hog" (nycklar i webbplats.py:s textlistor).
SPECIES = {
    "Squirrel": ("ekorre", "en", "squirrel", "lag"),
    "Magpie": ("skata", "en", "magpie", "forhojd"),
    "Raven": ("korp", "en", "raven", "forhojd"),
    "Crow": ("kråka", "en", "crow", "forhojd"),
    "Pigeon": ("duva", "en", "pigeon", "mattlig"),
    "Bird": ("fågel", "en", "bird", "mattlig"),
    "Sparrow": ("sparv", "en", "sparrow", "lag"),
    "Woodpecker": ("hackspett", "en", "woodpecker", "mattlig"),
    "Owl": ("uggla", "en", "owl", "mattlig"),
    "Blue jay": ("nötskrika", "en", "jay", "forhojd"),
    "Duck": ("and", "en", "duck", "lag"),
    "Goose": ("gås", "en", "goose", "mattlig"),
    "Eagle": ("örn", "en", "eagle", "hog"),
    "Falcon": ("falk", "en", "falcon", "hog"),
    "Swan": ("svan", "en", "swan", "mattlig"),
    "Chicken": ("höna", "en", "chicken", "lag"),
    "Turkey": ("kalkon", "en", "turkey", "mattlig"),
    "Cat": ("katt", "en", "cat", "hog"),
    "Dog": ("hund", "en", "dog", "hog"),
    "Hedgehog": ("igelkott", "en", "hedgehog", "lag"),
    "Mouse": ("mus", "en", "mouse", "mattlig"),
    "Hamster": ("hamster", "en", "hamster", "lag"),
    "Raccoon": ("tvättbjörn", "en", "raccoon", "hog"),
    "Fox": ("räv", "en", "fox", "hog"),
    "Rabbit": ("kanin", "en", "rabbit", "lag"),
    "Deer": ("rådjur", "ett", "deer", "mattlig"),
    "Horse": ("häst", "en", "horse", "mattlig"),
    "Bat (Animal)": ("fladdermus", "en", "bat", "mattlig"),
    "Frog": ("groda", "en", "frog", "lag"),
    "Lizard": ("ödla", "en", "lizard", "lag"),
    "Snake": ("orm", "en", "snake", "hog"),
    "Insect": ("insekt", "en", "insect", "lag"),
    "Butterfly": ("fjäril", "en", "butterfly", "lag"),
    "Moths and butterflies": ("fjäril", "en", "butterfly", "lag"),
    "Bee": ("bi", "ett", "bee", "lag"),
    "Spider": ("spindel", "en", "spider", "lag"),
    "Animal": ("djur", "ett", "animal", "mattlig"),
    "Mammal": ("däggdjur", "ett", "mammal", "mattlig"),
}
BY_GROUP = {
    "ekorre": ("ekorre", "en", "squirrel", "lag"),
    "fågel": ("fågel", "en", "bird", "mattlig"),
    "annat djur": ("djur", "ett", "animal", "mattlig"),
    "människa": ("människa", "en", "person", "lag"),
}


def info(name: str, group: str | None) -> tuple[str, str, str, str]:
    if name in SPECIES:
        return SPECIES[name]
    if group in BY_GROUP:
        return BY_GROUP[group]
    clean = name.lower()[:40]
    return (clean, "en", clean, "mattlig")


def names(name: str, group: str | None) -> dict:
    """{"sv": "Skata", "en": "Magpie"}"""
    sv, _, en, _ = info(name, group)
    return {"sv": sv.capitalize(), "en": en.capitalize()}
