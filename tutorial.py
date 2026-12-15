"""The game's own tutorial text, shown where the game shows it.

Dwarf Fortress teaches a new player as they go: its tutorial pops up beside the screen they are on
("As you enter new menus, there will be information and tips."). The words below are the game's own,
taken from the game program word for word, with only the colour codes and the sentences about the
tutorial window itself removed. Nothing here is ours.

Each entry: (menu path it belongs to, the game's text). A passage shows while she is in that menu or
anywhere below it, so the farming tips show in build > workshops > farming and in its submenus.
"""

SURVIVE = ("In order to keep your citizens alive in the unforgiving wilderness they will need shelter, drink, and food. "
           "By now you should have a room underground where your residents can hide from the creatures above.")

STILL = ("There are two ways to make drinks for your residents. This is done by building a Still from the Build menu "
         "using Workshops -> Farming -> Still. Once the Still is constructed, click on it and add the task "
         "Brew Drink from Plant (or fruit). If you have no suitable Plants, you may try Planting or Gathering. "
         "The task also requires a Barrel from the Carpenter's Workshop. If you survive until the caravan comes you "
         "may also trade for Drinks or Plants there. The number of Drink rations can be seen at the top of the screen.")

FARM = ("There's some food on the embark Wagon, and you can trade for food, but you can also grow your own. "
        "The Wagon comes with some Seeds, but as you might expect, these crops must be grown underground! "
        "Using Mining orders, you'll need to carve out a rectangular area underground for your Farmplot. "
        "The underground rectangle must be near the surface, where there is soil (loam, clay, or sand.) "
        "One level down should suffice, before you hit rock. The highest mountain elevations do not have soil. "
        "Make sure to leave the ceiling above intact so the underground soil doesn't receive any sunlight. "
        "With a subterranean soil floor exposed, you can place an underground Farmplot. This isn't rich soil, "
        "but will suffice for now. Dig deeper to find better soil. Select Farmplot from the Build menu. "
        "It's in Workshops -> Farming -> Farmplot. Place the Farmplot on the subterranean soil. "
        "You need to select the crops to be grown each season. Click on the Farmplot you placed to pull up the "
        "Farming menu. Plump Helmets are edible and the default Wagon comes with Plump Helmet Spawn, which are "
        "their \"seeds\". Note that you can obtain aboveground Seeds from trade or by eating gathered Plants, but "
        "aboveground farming exposes your Planters to dangers and the elements. Now your Planters, those that can "
        "access both the Farmplot and the Spawn, will plant the field, and after a period of growth, they'll be "
        "harvested.")

FISH = ("If there is a river or pond nearby you may consider fishing. If the water isn't frozen, a worker with the "
        "fishing labor assigned will begin fishing automatically. You can optionally choose to designate a Fishing "
        "zone if you don't want your workers going far afield. Remember, your workers do not eat raw fish! "
        "You must build a Fishery to prepare them. Do this by selecting Workshops -> Farming -> Fishery.")

BUTCHER = ("Meat from Livestock you slaughter is a source of food. To slaughter an Animal you must first build a "
           "Butcher's Shop. Do this by selecting the building in Workshops -> Farming -> Butcher. Once the shop is "
           "built, open the Creatures info menu. From there select the Pets/Livestock tab. There you can select "
           "which Animals to slaughter. Note that some Livestock must eat vegetation to survive.")

GATHER = ("It is possible to survive by gathering plants outside. Do this by selecting the Gathering order. "
          "Then draw a rectangle over the bushes you wish to search.")

WATER = ("Absent alcohol and in warmer weather, you can designate a Water Source from the Zones menu at a river or "
         "pond, so that your residents have water to drink. You'll want one of these anyway for other purposes, "
         "like cleaning and certain Workshop tasks. You may find water underground.")

WORKSHOP = ("Your industrious citizens will perform any task added to the Workshop. Most objects that are placed, "
            "like Doors and Furniture, must first be built in a Workshop. Furniture created at the Carpenter's "
            "Workshop usually takes one Wood to build. Add a task and make a Bed.")

BED = ("Now that you have a Bed you can place in it the fortress. Use the Build menu to place it in a room "
       "underground, just like the Workshop. Dig a new room first if you like. Beds are found in the Furniture "
       "category. Unlike Workshops, Beds must be placed underground. With a Bed placed, your workers will have "
       "somewhere to sleep. Later you can create a room with a Door and use the Zones menu to assign an official "
       "Bedroom for each resident.")

STORE = ("If you find that your stockpiles are filling up too fast, you can create room by building Bins, Barrels, "
         "and Bags. Barrels are used to store Food. Bags are used to store Seeds (and some other things like Sand). "
         "Bins hold just about everything else except Furniture, Wood and Boulders. The Carpenter's Workshop is the "
         "best place to make lightweight Bins and Barrels, but they can also be made at the Stoneworker's Shop and "
         "the Metalsmith's Forge. Bags are created at the Clothier's Shop or the Leatherworks.")

WELL = ("Non-alcoholic water is essential to a functioning fortress. The most favored place to get it is from a "
        "Well. Wells require a Bucket, Blocks, a Rope or Chain, and Mechanisms. They can be built over any body of "
        "water. It is possible to find water underground, or divert it from the surface.")

MECHANISMS = ("Most require Mechanisms made at the Mechanic's Shop, using Workshops -> Mechanic.")

LABOR = ("Some essential tasks must be assigned from the Labor menu. If you haven't suffered any casualties, you "
         "should have these labors assigned already. But if one of these brave workers falls, you'll need to assign "
         "somebody to these duties.")

WORK_DETAILS = ("Work details are one way you can control which workers do which tasks, and they are the only way to "
                "assign certain tasks like mining, woodcutting, hunting, and fishing. Generally, almost every task "
                "will be available for every citizen, but you can both restrict both citizens and tasks.")

CHOP = ("Set tree chopping orders. Select the base of the tree so that the woodcutter can reach it. Assign a "
        "woodcutter to the work detail if necessary. The woodcutter requires an axe.")

MINING = ("Dig a rectangle underground big enough for a large Stockpile and some Workshops. Consider that most "
          "Workshops are 3x3 squares. Mining through the stone layers further down may take longer, but it leaves "
          "Boulders which are an essential building material.")

TIPS = [
    ((), SURVIVE),
    (("gather plants",), GATHER),
    (("build",), FARM),
    (("build",), FISH),
    (("build",), STILL),
    (("build",), BUTCHER),
    (("build", "workshops"), WORKSHOP),
    (("build", "furniture"), BED),
    (("build", "machines and fluids"), WELL),
    (("build", "machines and fluids"), MECHANISMS),
    (("build", "furniture"), STORE),
    (("zones (locations)",), WATER),
    (("labor",), LABOR),
    (("labor",), WORK_DETAILS),
    (("chop trees",), CHOP),
    (("dig",), MINING),
    (("workshop tasks", "at the still"), STILL),
    (("workshop tasks", "at the carpenter"), STORE),
]


def tips_for(where):
    """The game's own passages for the menu she is in (a list of names from the top), in order."""
    where = tuple(where)
    seen, out = set(), []
    for path, text in TIPS:
        if where[:len(path)] == path and (path or not where) and text not in seen:
            seen.add(text)
            out.append(text)
    return out
