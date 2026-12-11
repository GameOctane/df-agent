-- What the game calls items. Our scripts must never show the overseer the internal item_type names
-- ("TRAPPARTS"): a player reads "Mechanisms". Loaded by overseer.lua.

-- The category headings of the Stocks screen, read off the screen of DF 53.17, one for every item type.
local categories = {
    BAR = 'Bars', SMALLGEM = 'Cut gems', BLOCKS = 'Blocks', ROUGH = 'Rough gems', BOULDER = 'Boulders',
    WOOD = 'Logs', DOOR = 'Doors', FLOODGATE = 'Floodgates', BED = 'Beds', CHAIR = 'Thrones', CHAIN = 'Chains',
    FLASK = 'Flasks', GOBLET = 'Goblets', INSTRUMENT = 'Musical instruments', TOY = 'Toys', WINDOW = 'Windows',
    CAGE = 'Cages', BARREL = 'Barrels', BUCKET = 'Buckets', ANIMALTRAP = 'Animal traps', TABLE = 'Tables',
    COFFIN = 'Coffins', STATUE = 'Statues', CORPSE = 'Corpses', WEAPON = 'Weapons', ARMOR = 'Armor',
    SHOES = 'Footwear', SHIELD = 'Shields/bucklers', HELM = 'Headwear', GLOVES = 'Handwear', BOX = 'Boxes',
    BAG = 'Bags', BIN = 'Bins', ARMORSTAND = 'Armor stands', WEAPONRACK = 'Weapon racks', CABINET = 'Cabinets',
    FIGURINE = 'Figurines', AMULET = 'Amulets', SCEPTER = 'Scepters', AMMO = 'Ammunition', CROWN = 'Crowns',
    RING = 'Rings', EARRING = 'Earrings', BRACELET = 'Bracelets', GEM = 'Large gems', ANVIL = 'Anvils',
    CORPSEPIECE = 'Body parts', REMAINS = 'Remains', MEAT = 'Meat', FISH = 'Fish', FISH_RAW = 'Raw fish',
    VERMIN = 'Small live animals', PET = 'Small tame animals', SEEDS = 'Seeds', PLANT = 'Plants',
    SKIN_TANNED = 'Tanned hides', PLANT_GROWTH = 'Leaves and fruit', THREAD = 'Thread', CLOTH = 'Cloth',
    TOTEM = 'Totems', PANTS = 'Legwear', BACKPACK = 'Backpacks', QUIVER = 'Quivers',
    CATAPULTPARTS = 'Catapult parts', BALLISTAPARTS = 'Ballista parts', SIEGEAMMO = 'Siege ammo',
    BALLISTAARROWHEAD = 'Ballista arrow heads', TRAPPARTS = 'Mechanisms', TRAPCOMP = 'Trap components',
    DRINK = 'Drinks', POWDER_MISC = 'Powder', CHEESE = 'Cheese', FOOD = 'Prepared meals', LIQUID_MISC = 'Liquid',
    COIN = 'Coins', GLOB = 'Glob', ROCK = 'Small rock', PIPE_SECTION = 'Pipe section', HATCH_COVER = 'Hatch covers',
    GRATE = 'Grates', QUERN = 'Querns', MILLSTONE = 'Millstones', SPLINT = 'Splints', CRUTCH = 'Crutches',
    TRACTION_BENCH = 'Traction benches', ORTHOPEDIC_CAST = 'Limb/body casts', TOOL = 'Tools', SLAB = 'Slabs',
    EGG = 'Egg', BOOK = 'Codices', SHEET = 'Sheet', BRANCH = 'Branches', BOLT_THROWER_PARTS = 'Bolt thrower parts',
}

-- Where the build menu's "Needs ..." says something else than the item type's own words. Read off that
-- menu; the keys are item types, and the tool uses a building can ask for.
local needs = {
    ANIMALTRAP = 'empty animal trap', ARMORSTAND = 'armor stand', BALLISTAPARTS = '3 ballista parts',
    BAR = 'building material bars', BARREL = 'empty barrel', BIN = 'empty bin', BOX = 'empty box',
    BUCKET = 'empty bucket', CATAPULTPARTS = '3 catapult parts', SMALLGEM = '3 cut gems', TRAPCOMP = 'screw trap component',
    TRAPPARTS = 'mechanisms', WEAPONRACK = 'weapon rack', WOOD = 'logs', PLACE_OFFERING = 'offering placement',
    CHAIN = 'rope/chain', INSTRUMENT = 'item', DISPLAY_OBJECT = 'display object', NEST_BOX = 'nest box', BLOCKS = 'blocks',
}

-- A heading of the Stocks screen, in lower case: "mechanisms".
local function category(item_type)
    local name = df.item_type[item_type]
    return categories[name] and categories[name]:lower() or name:lower():gsub('_', ' ')  -- a type added by a new version
end

-- Weapons and tools are told apart on that screen by their own names: "picks", "large daggers", "wheelbarrows".
local function of_subtype(def)
    local adjective = def.adjective ~= '' and def.adjective .. ' ' or ''
    return dfhack.df2utf(adjective .. def.name_plural)
end

return {categories = categories, needs = needs, category = category, of_subtype = of_subtype}
