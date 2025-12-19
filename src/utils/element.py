from enum import Enum, auto

class Element(Enum):
    WATER = auto()
    FIRE = auto()
    GRASS = auto()
    ELECTRIC = auto()
    ROCK = auto()
    GROUND = auto()
    ICE = auto()
    FLYING = auto()
    PSYCHIC = auto()
    NORMAL = auto()
    # Add more as needed

# Strengths and weaknesses mapping
ELEMENT_STRENGTHS = {
    Element.WATER:    [Element.FIRE, Element.ROCK, Element.GROUND],
    Element.FIRE:     [Element.GRASS, Element.ICE],
    Element.GRASS:    [Element.WATER, Element.ROCK, Element.GROUND],
    Element.ELECTRIC: [Element.WATER, Element.FLYING],
    Element.ROCK:     [Element.FIRE, Element.ICE, Element.FLYING],
    Element.GROUND:   [Element.FIRE, Element.ELECTRIC, Element.ROCK],
    Element.ICE:      [Element.GRASS, Element.GROUND, Element.FLYING],
    # ...
}

ELEMENT_WEAKNESSES = {
    Element.WATER:    [Element.GRASS, Element.ELECTRIC],
    Element.FIRE:     [Element.WATER, Element.ROCK, Element.GROUND],
    Element.GRASS:    [Element.FIRE, Element.ICE, Element.FLYING],
    Element.ELECTRIC: [Element.GROUND],
    Element.ROCK:     [Element.WATER, Element.GRASS, Element.GROUND],
    Element.GROUND:   [Element.WATER, Element.GRASS, Element.ICE],
    Element.ICE:      [Element.FIRE, Element.ROCK],
    # ...
}

def is_strong_against(attacker: Element, defender: Element) -> bool:
    return defender in ELEMENT_STRENGTHS.get(attacker, [])

def is_weak_against(attacker: Element, defender: Element) -> bool:
    return defender in ELEMENT_WEAKNESSES.get(attacker, [])

# Example usage:
# is_strong_against(Element.WATER, Element.FIRE) -> True
# is_weak_against(Element.FIRE, Element.WATER) -> True
