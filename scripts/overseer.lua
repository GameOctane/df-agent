-- Runs inside the game, for the clueless overseer.
--   look            print the fort as JSON, with every action that is possible right now
--   do VERB ARGS    carry one of them out
-- It reports only what a player could see. Finding places to dig still skips hidden water.
local json = require('json')
local args = {...}

local KEY = 'df-agent/overseer'
local state = dfhack.persistent.getSiteData(KEY)
if not state then
    local p = dfhack.units.getCitizens()[1].pos
    state = {origin = {x = p.x, y = p.y, z = p.z}, rooms = {}}
    dfhack.persistent.saveSiteData(KEY, state)
end
local origin = state.origin
local names = assert(loadfile(dfhack.getDFPath() .. '/agent/names.lua'))()
local shape, material = df.tiletype_shape, df.tiletype_material

local function tile(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    if not tt then return end
    local d, occupancy = dfhack.maps.getTileFlags(x, y, z)
    return df.tiletype.attrs[tt], d, occupancy
end

local function walkable(x, y, z)
    return dfhack.maps.canWalkBetween(xyz2pos(origin.x, origin.y, origin.z), xyz2pos(x, y, z))
end

local function diggable(x, y, z)
    local a, d = tile(x, y, z)
    if not a or a.shape ~= shape.WALL or d.flow_size > 0 or d.water_table
            or d.dig ~= df.tile_dig_designation.No then return false end
    return a.material == material.SOIL or a.material == material.STONE or a.material == material.MINERAL
end

local function room_tiles(x1, y1, size)
    local t = {}
    for y = y1, y1 + size - 1 do
        for x = x1, x1 + size - 1 do t[#t + 1] = {x, y} end
    end
    return t
end

local function all(tiles, z)
    for _, t in ipairs(tiles) do
        if not diggable(t[1], t[2], z) then return false end
    end
    return true
end

local sides = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}}

-- the corner of a room of this size lying two steps from x,y in direction d
local function corner(x, y, d, size)
    local half = size // 2
    return d[1] == 1 and x + 2 or d[1] == -1 and x - size - 1 or x - half,
           d[2] == 1 and y + 2 or d[2] == -1 and y - size - 1 or y - half
end

-- Nearest place for a room: into a wall beside ground a dwarf can reach, else down new stairs.
local function find_site(size, depth)
    local z = origin.z + depth
    local maxx, maxy = dfhack.maps.getTileSize()
    local best, best_distance
    local function search(test)
        for y = 8, maxy - 9 do
            for x = 8, maxx - 9 do
                local distance = math.abs(x - origin.x) + math.abs(y - origin.y)
                if not best or distance < best_distance then
                    local found = test(x, y)
                    if found then best, best_distance = found, distance end
                end
            end
        end
    end
    local function beside(x, y, stairs)
        for _, d in ipairs(sides) do
            local x1, y1 = corner(x, y, d, size)
            local corridor = {x + d[1], y + d[2]}
            local room = room_tiles(x1, y1, size)
            if diggable(corridor[1], corridor[2], z) and all(room, z) then
                return {x = x1, y = y1, z = z, size = size, corridor = corridor, stairs = stairs}
            end
        end
    end
    search(function(x, y)
        local a = tile(x, y, z)
        if a and a.shape ~= shape.WALL and walkable(x, y, z) then return beside(x, y) end
    end)
    if not best and depth < 0 then
        search(function(x, y)
            local a, _, occupancy = tile(x, y, origin.z)
            if not (a and a.shape == shape.FLOOR and occupancy.building == 0
                    and walkable(x, y, origin.z)) then return end
            for level = origin.z - 1, z, -1 do
                if not diggable(x, y, level) then return end
            end
            return beside(x, y, {x, y})
        end)
    end
    if best then
        local a = tile(best.x, best.y, z)
        best.soil = a.material == material.SOIL
    end
    return best
end

local function where(x, y, z)
    local dx, dy, parts = x - origin.x, y - origin.y, {}
    if dy ~= 0 then parts[#parts + 1] = math.abs(dy) .. (dy < 0 and ' north' or ' south') end
    if dx ~= 0 then parts[#parts + 1] = math.abs(dx) .. (dx < 0 and ' west' or ' east') end
    local level = z == origin.z and 'ground level' or (origin.z - z) .. ' level(s) down'
    return (parts[1] and table.concat(parts, ', ') .. ', ' or '') .. level
end

local function dug(room)
    local n = 0
    for _, t in ipairs(room_tiles(room.x, room.y, room.size)) do
        local a, d = tile(t[1], t[2], room.z)
        if a.shape ~= shape.WALL and not d.hidden then n = n + 1 end  -- stairs built in it were dug too
    end
    return n
end

local function digging_ordered(room)  -- any tile of it still marked, or being dug
    for _, t in ipairs(room_tiles(room.x, room.y, room.size)) do
        local _, d = tile(t[1], t[2], room.z)
        if d.dig ~= df.tile_dig_designation.No then return true end
    end
    local l = df.global.world.jobs.list.next
    while l do
        local p = l.item.pos
        if p.z == room.z and p.x >= room.x and p.x < room.x + room.size and p.y >= room.y and p.y < room.y + room.size then
            return true
        end
        l = l.next
    end
end

-- A free floor tile (or 3x3 square) in a room, or outdoors near the start. As for a player,
-- shrubs, saplings and loose stone do not stop building.
local function spot(room, size)
    local function free(x, y, z)
        for _, t in ipairs(room_tiles(x, y, size)) do
            local a = tile(t[1], t[2], z)
            if not a or not (a.shape == shape.FLOOR or a.shape == shape.SHRUB or a.shape == shape.SAPLING
                             or a.shape == shape.PEBBLES or a.shape == shape.BOULDER) or not walkable(t[1], t[2], z) then return false end
        end
        return dfhack.buildings.checkFreeTiles(xyz2pos(x, y, z), {x = size, y = size})
    end
    if room then
        for y = room.y, room.y + room.size - size do
            for x = room.x, room.x + room.size - size do
                if free(x, y, room.z) then return x, y, room.z end
            end
        end
        return
    end
    for r = 2, 80 do
        for dy = -r, r do
            for dx = -r, r do
                local x, y = origin.x + dx, origin.y + dy
                if math.max(math.abs(dx), math.abs(dy)) == r and free(x, y, origin.z) then
                    return x, y, origin.z
                end
            end
        end
    end
end

local function usable(item)
    local f = item.flags
    return not (f.rotten or f.trader or f.forbid or f.dump or f.garbage_collect or f.removed
                or f.hostile or f.in_building or f.construction)
end

-- An item's name as the stocks list shows it: "dwarven rum", "plump helmet". Males and females as one.
local function kind_name(item)
    return (dfhack.df2utf(dfhack.items.getDescription(item, 1)):gsub('%s*%[%d+%]', ''):gsub(', ♀', ''):gsub(', ♂', ''))
end

-- names, if given, collects how many of each kind went into the total
local function count(kind, names)
    local n = 0
    for _, item in ipairs(df.global.world.items.other[kind]) do
        local plant = kind == 'PLANT' or kind == 'PLANT_GROWTH'  -- most leaves and grains cannot be eaten
        if usable(item) and (not plant or dfhack.matinfo.decode(item).material.flags.EDIBLE_RAW) then
            n = n + item:getStackSize()
            if names then
                local what = kind_name(item)
                names[what] = (names[what] or 0) + item:getStackSize()
            end
        end
    end
    return n
end

-- Everything a player can build, straight from the game's own lists. Names only: no advice.
local function words(name)  -- 'MetalsmithsForge' -> 'metalsmiths_forge'
    return (name:gsub('(%l)(%u)', '%1_%2'):lower())
end

local function slug(text)
    return (dfhack.df2utf(text):lower():gsub('[^%w]+', '_'):gsub('^_', ''):gsub('_$', ''))
end

local kinds, kind_list = {}, {}  -- key -> {type, subtype, label, group}
local function kind(key, btype, subtype, group)
    kinds[key] = {type = btype, subtype = subtype, label = key:gsub('_', ' '), group = group}
    kind_list[#kind_list + 1] = key
end
local function subtypes(btype, enum, group, suffix, skip)
    for i = enum._first_item, enum._last_item do
        local name = enum[i]
        if name and i >= 0 and not skip[name] and not name:find('^Track') then kind(words(name) .. suffix, btype, i, group) end
    end
end
local types = df.building_type
subtypes(types.Workshop, df.workshop_type, 'workshop', '', {Custom = true, Tool = true})
subtypes(types.Furnace, df.furnace_type, 'furnace', '', {Custom = true})
subtypes(types.Construction, df.construction_type, 'construction', '', {NONE = true})
subtypes(types.Trap, df.trap_type, 'trap or lever', '', {})
subtypes(types.SiegeEngine, df.siegeengine_type, 'siege engine', '', {NONE = true})
local elsewhere = {Workshop = true, Furnace = true, Construction = true, Trap = true, SiegeEngine = true,
    Wagon = true, Stockpile = true, Civzone = true, FarmPlot = true, Shop = true, Nest = true}
for i = types._first_item, types._last_item do
    local name = types[i]
    if name and i >= 0 and not elsewhere[name] then kind(words(name), i, -1, 'furniture and fittings') end
end

-- The headings and names of the game's own build menu, read off its screen.
local layout = {
    {{'workshops', 'farming'}, 'still butchers tanners fishery kitchen farmers quern kennels hive nest_box'},
    {{'workshops', 'clothing and leather'}, 'leatherworks loom clothiers dyers'},
    {{'workshops', 'furnaces'}, 'glass_furnace kiln magma_glass_furnace magma_kiln magma_smelter smelter wood_furnace'},
    {{'furniture'}, 'bed chair table box cabinet coffin slab statue traction_bench bookcase display_furniture offering_place instrument'},
    {{'doors and hatches'}, 'door hatch'},
    {{'constructions'}, 'grate_floor grate_wall bars_vertical bars_floor window_glass window_gem bridge support road_paved road_dirt track_stop'},
    {{'machines and fluids'}, 'lever rollers well floodgate screw_pump water_wheel windmill gear_assembly axle_horizontal axle_vertical millstone'},
    {{'cages and restraints'}, 'chain cage animal_trap'},
    {{'military'}, 'archery_target weaponrack armor_stand armorstand ballista catapult bolt_thrower'},
    {{'traps'}, 'weapon'},
    {{}, 'trade_depot'},
}
local shown_as = {box = 'chest', coffin = 'burial', chain = 'rope/chain', masons = 'stoneworker',
    craftsdwarfs = 'crafts', carpenters = 'carpenter', mechanics = 'mechanic', jewelers = 'jeweler',
    bowyers = 'bowyer', weapon = 'upright weapon/spike', farmers = 'farmer', butchers = 'butcher', tanners = 'tanner',
    kennels = "vermin catcher's shop", display_furniture = 'display', grate_wall = 'wall grate',
    grate_floor = 'floor grate', bars_vertical = 'vertical bars', bars_floor = 'floor bars',
    window_glass = 'glass window', window_gem = 'gem window', road_dirt = 'dirt road', road_paved = 'paved road',
    axle_horizontal = 'horizontal axle', axle_vertical = 'vertical axle', weaponrack = 'weapon rack',
    armorstand = 'armor stand', stone_fall_trap = 'stone-fall trap'}
local listed = {}
for _, entry in ipairs(layout) do
    for key in entry[2]:gmatch('%S+') do listed[key] = entry[1] end
end
for key, k in pairs(kinds) do
    k.menu = listed[key] or (k.group == 'workshop' and {'workshops'}) or (k.group == 'furnace' and {'workshops', 'furnaces'})
        or (k.group == 'construction' and {'constructions'}) or (k.group == 'trap or lever' and {'traps'})
        or (k.group == 'siege engine' and {'military'}) or {'furniture'}
    k.label = shown_as[key] or k.label
end

local function size_of(k)
    local _, width, height = dfhack.buildings.getCorrectSize(3, 3, k.type, k.subtype, -1, 0)
    return width or 1, height or 1
end

-- built or waiting to be built, by key
local function standing()
    local found = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        for _, key in ipairs(kind_list) do
            local k = kinds[key]
            local sub = b:getSubtype()
            if b:getType() == k.type and (k.subtype == -1 or sub == k.subtype) then
                found[key] = found[key] or {}
                table.insert(found[key], b)
                break
            end
        end
    end
    return found
end

-- The reactions this civilisation may use in a fortress. The raws also hold adventurers' crafting and
-- other peoples' instruments, which no fortress menu shows.
local permitted
local function in_fortress(code)
    if not permitted then
        permitted = {}
        local civ = df.historical_entity.find(df.global.plotinfo.civ_id)
        for _, id in ipairs(civ.entity_raw.workshops.permitted_reaction_id) do
            permitted[df.global.world.raws.reactions.reactions[id].code] = true
        end
    end
    return permitted[code] or false
end

-- the task lists of the workshops and furnaces
local tasks = assert(loadfile(dfhack.getDFPath() .. '/agent/menus.lua'))({usable = usable, slug = slug,
    permitted = in_fortress})
local made = {}  -- by building kind, worked out once a run
local function recipes(k)
    made[k] = made[k] or tasks(k)
    return made[k]
end

local function plots_in(room)
    return room and dfhack.buildings.findAtTile(room.x, room.y, room.z)
end

local function underground(plant)
    for name, set in pairs(plant.flags) do
        if set and tostring(name):match('^BIOME_SUBTERRANEAN') then return true end
    end
    return false
end

-- Like choosing from a plot's menu: a crop needs seeds in stock, the right season and the right
-- place (surface biomes are not checked). Returns what is planted in each plot now.
local function tend_farms()
    local seeds = {}
    for _, item in ipairs(df.global.world.items.other.SEEDS) do
        local f = item.flags
        if not (f.rotten or f.trader or f.forbid or f.removed or f.garbage_collect) then
            seeds[item.mat_index] = true
        end
    end
    local report = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.FarmPlot then
            local d = dfhack.maps.getTileFlags(b.x1, b.y1, b.z)
            for season, flag in ipairs({'SPRING', 'SUMMER', 'AUTUMN', 'WINTER'}) do
                local choice = -1
                for i, plant in ipairs(df.global.world.raws.plants.all) do
                    if seeds[i] and plant.flags[flag] and underground(plant) == d.subterranean then
                        choice = i
                        if plant.id == 'MUSHROOM_HELMET_PLUMP' then break end
                    end
                end
                b.plant_id[season - 1] = choice
            end
            local place = d.subterranean and 'underground' or 'outdoors'
            for i, plant in ipairs(df.global.world.raws.plants.all) do  -- the overseer's own choice, if it can grow
                if plant.id == (state.crops or {})[place] and seeds[i] then
                    for season, flag in ipairs({'SPRING', 'SUMMER', 'AUTUMN', 'WINTER'}) do
                        if plant.flags[flag] then b.plant_id[season - 1] = i end
                    end
                end
            end
            local now = b.plant_id[df.global.cur_season]
            local said
            if now >= 0 then
                local tiles, planted = 0, 0
                for x = b.x1, b.x2 do
                    for y = b.y1, b.y2 do
                        if dfhack.buildings.containsTile(b, x, y) then tiles = tiles + 1 end
                    end
                end
                for _, p in ipairs(df.global.world.plants.all) do  -- of the kind the plot is set to
                    if p.pos.z == b.z and p.pos.x >= b.x1 and p.pos.x <= b.x2 and p.pos.y >= b.y1 and p.pos.y <= b.y2
                        and dfhack.buildings.containsTile(b, p.pos.x, p.pos.y) and p.material == now then
                        planted = planted + 1
                    end
                end
                said = ('planting %s (%d of %d tiles have a plant)'):format(
                    dfhack.df2utf(df.global.world.raws.plants.all[now].name_plural), planted, tiles)
            else
                local when = {}
                for season, name in ipairs({'spring', 'summer', 'autumn', 'winter'}) do
                    if b.plant_id[season - 1] >= 0 then when[#when + 1] = name end
                end
                said = #when == 0 and 'no seed in stock grows here'
                    or 'no seed in stock grows here now, one does in ' .. table.concat(when, ', ')
            end
            report[#report + 1] = ('farm plot %s: %s'):format(place, said)
        end
    end
    return report
end

-- plants a player could see, nearest first
local function plants(want_tree, limit)
    local found = {}
    for _, p in ipairs(df.global.world.plants.all) do
        local a, d = tile(p.pos.x, p.pos.y, p.pos.z)
        local right = a and not d.hidden and (want_tree and p.tree_info ~= nil
            or not want_tree and a.shape == shape.SHRUB)
        if right and dfhack.designations.canMarkPlant(p) then found[#found + 1] = p end
    end
    local function distance(p)
        return math.abs(p.pos.x - origin.x) + math.abs(p.pos.y - origin.y) + 10 * math.abs(p.pos.z - origin.z)
    end
    table.sort(found, function(a, b) return distance(a) < distance(b) end)
    while #found > limit do table.remove(found) end
    return found
end

local actions = {}
local function reply(ok, message) print(json.encode({ok = ok, message = message}, {pretty = false})) end

function actions.dig(size, depth)
    size, depth = math.tointeger(tonumber(size)), math.tointeger(tonumber(depth))
    local site = find_site(size, depth)
    if not site then return reply(false, 'nowhere to dig that') end
    local function mark(x, y, z, kind)
        local _, d = tile(x, y, z)
        d.dig = df.tile_dig_designation[kind or 'Default']
        dfhack.maps.getTileBlock(x, y, z).flags.designated = true
    end
    if site.stairs then
        local x, y = site.stairs[1], site.stairs[2]
        mark(x, y, origin.z, 'DownStair')
        for level = origin.z - 1, site.z + 1, -1 do mark(x, y, level, 'UpDownStair') end
        mark(x, y, site.z, 'UpStair')
    end
    mark(site.corridor[1], site.corridor[2], site.z)
    for _, t in ipairs(room_tiles(site.x, site.y, size)) do mark(t[1], t[2], site.z) end
    state.rooms[#state.rooms + 1] = {x = site.x, y = site.y, z = site.z, size = size, soil = site.soil}
    dfhack.persistent.saveSiteData(KEY, state)
    reply(true, ('marked room %d for digging'):format(#state.rooms))
end

-- What the game's build menu would say is missing, in its words after "Needs", such as "blocks, mechanisms".
-- Read off that menu in DF 53.17. Nil if it can be placed.
local three = {SMALLGEM = true, BALLISTAPARTS = true, CATAPULTPARTS = true}
local empty = {BUCKET = true, BOX = true, BIN = true, ANIMALTRAP = true}

function needs(k)
    local ok, filters = pcall(dfhack.buildings.getFiltersByType, {}, k.type, k.subtype, -1)
    local missing = {}
    for _, f in ipairs(ok and filters or {}) do
        local fire, magma = f.flags2 and f.flags2.fire_safe, f.flags2 and f.flags2.magma_safe
        local kind = f.item_type and df.item_type[f.item_type]
        local vector = f.vector_id and df.job_item_vector_id[f.vector_id]
        -- a trap or pump asks for a kind of weapon, not an item type
        local spike = not kind and vector == 'ANY_SPIKE'
        local weapon = not kind and vector == 'ANY_WEAPON'
        local screw = kind == 'TRAPCOMP' and k.type == df.building_type.ScrewPump
        local have = 0
        for _, list in ipairs(screw and {'TRAPCOMP'} or (spike or weapon) and {vector} or kind and {vector or kind}
                              or ((fire or magma) and {'BOULDER', 'BLOCKS'} or {'WOOD', 'BOULDER', 'BLOCKS'})) do
            for _, i in ipairs(df.global.world.items.other[list]) do
                local ore = list == 'BOULDER' and i:getMaterial() == 0
                            and df.global.plotinfo.economic_stone[i:getMaterialIndex()] == true
                local tool = f.has_tool_use and f.has_tool_use >= 0
                local fits = usable(i) and not i.flags.in_job and not ore and (not tool or i:hasToolUse(f.has_tool_use))
                    and (not empty[list] or #dfhack.items.getContainedItems(i) == 0)
                if fits and screw then fits = i.subtype.id:find('SCREW') ~= nil end
                if fits and (magma or fire) then  -- nothing that melts, burns or is damaged at that heat
                    local m = dfhack.matinfo.decode(i)
                    for _, point in ipairs({'melting_point', 'boiling_point', 'ignite_point', 'heatdam_point'}) do
                        local at = m and m.material.heat[point]
                        fits = fits and at ~= nil and (at == 60001 or at > (magma and 12000 or 11000))
                    end
                end
                if fits then have = have + i:getStackSize() end
            end
        end
        local want = f.quantity and f.quantity > 0 and f.quantity or three[kind] and 3 or 1
        if have < want then
            local use = f.has_tool_use and f.has_tool_use >= 0 and df.tool_uses[f.has_tool_use]
            if kind == 'TOOL' and use then kind = words(use):upper() end
            local said = kind and (names.needs[kind] or kind:lower():gsub('_', ' '))
                or (spike or weapon) and 'item'
                or magma and 'magma-safe building material' or fire and 'fire-safe building material'
                or 'building material'
            if kind == 'BAR' then
                said = k.type == df.building_type.Construction and k.subtype == df.construction_type.ReinforcedWall
                    and 'metal bars' or 'building material bars'
            end
            missing[#missing + 1] = said
        end
    end
    if #missing > 0 then return table.concat(missing, ', ') end
end

-- A well hangs over a hole: open space seen from here, beside floor a dwarf can stand on. The game takes the
-- order on solid ground and then drops it without a word, which no player could do.
local function hole(room)
    local function open(x, y, z)
        local d = dfhack.maps.getTileFlags(x, y, z)
        local a = tile(x, y, z)
        if not d or d.hidden or not a or not (a.shape == shape.EMPTY or a.shape == shape.RAMP_TOP)
                or dfhack.buildings.findAtTile(x, y, z) then return false end
        for _, side in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
            local beside = tile(x + side[1], y + side[2], z)
            if beside and beside.shape == shape.FLOOR and walkable(x + side[1], y + side[2], z) then return true end
        end
        return false
    end
    if room then
        for y = room.y, room.y + room.size - 1 do
            for x = room.x, room.x + room.size - 1 do if open(x, y, room.z) then return x, y, room.z end end
        end
        return
    end
    for r = 1, 80 do
        for dy = -r, r do
            for dx = -r, r do
                local x, y = origin.x + dx, origin.y + dy
                if math.max(math.abs(dx), math.abs(dy)) == r and open(x, y, origin.z) then return x, y, origin.z end
            end
        end
    end
end

function actions.build(key, number)
    local k = kinds[key]
    if not k then return reply(false, 'no such building') end
    local lack = needs(k)  -- as for a player: it cannot be placed without them
    if lack then return reply(false, 'needs ' .. lack) end
    local width, height = size_of(k)
    local room = state.rooms[tonumber(number)]
    local x, y, z
    if k.type == df.building_type.Well then
        x, y, z = hole(room)
        if not x then return reply(false, 'needs open space below') end
    else
        x, y, z = spot(room, math.max(width, height))
        if not x then return reply(false, 'no free space for it there') end
    end
    local ok, b, err = pcall(dfhack.buildings.constructBuilding, {type = k.type, subtype = k.subtype,
        pos = xyz2pos(x, y, z), width = width, height = height})
    if not ok or not b then return reply(false, 'could not place it: ' .. tostring(ok and err or b)) end
    reply(true, 'ordered: ' .. k.label)
end

function actions.make(key, name)
    local k = kinds[key]
    for _, b in ipairs(standing()[key] or {}) do
        if b:getBuildStage() == b:getMaxBuildStage() and #b.jobs < 5 then
            for _, r in ipairs(recipes(k)) do
                if r.name == name then
                    local job = df.job:new()
                    for field, value in pairs(r.job.job_fields) do job[field] = value end
                    if r.job.whole then job.specflag.whole = r.job.whole end
                    job.pos = xyz2pos(b.centerx, b.centery, b.z)
                    job.general_refs:insert('#', {new = df.general_ref_building_holderst, building_id = b.id})
                    for _, item in ipairs(r.job.items) do
                        local want = df.job_item:new()
                        want:assign(item)
                        job.job_items.elements:insert('#', want)
                    end
                    if r.job.category then job.material_category[r.job.category] = true end
                    b.jobs:insert('#', job)
                    dfhack.job.linkIntoWorld(job, true)
                    dfhack.job.checkBuildingsNow()
                    return reply(true, 'queued ' .. name:gsub('_', ' '))
                end
            end
        end
    end
    reply(false, 'no finished workshop that can do that')
end

function actions.farm(number)
    local room = state.rooms[tonumber(number)]
    local x, y, z = spot(room, 3)
    if not x then return reply(false, 'no free 3x3 floor') end
    local b = dfhack.buildings.constructBuilding{type = df.building_type.FarmPlot,
        pos = xyz2pos(x, y, z), width = 3, height = 3}
    if not b then return reply(false, 'could not lay a plot there') end
    tend_farms()
    reply(true, 'ordered a farm plot')
end

function actions.gather()
    local list = plants(false, 20)
    for _, p in ipairs(list) do dfhack.designations.markPlant(p) end
    reply(#list > 0, ('marked %d shrubs to gather'):format(#list))
end

function actions.chop()
    local list = plants(true, 5)
    for _, p in ipairs(list) do dfhack.designations.markPlant(p) end
    reply(#list > 0, ('marked %d trees to fell'):format(#list))
end

function actions.wait() reply(true, 'waited') end

local function map()
    local rows = {}
    for y = origin.y - 8, origin.y + 8 do
        local row = {}
        for x = origin.x - 12, origin.x + 12 do
            local a, d, occupancy = tile(x, y, origin.z)
            local c = ' '
            if x == origin.x and y == origin.y then c = '@'
            elseif not a or d.hidden then c = '?'
            elseif occupancy.building > 0 then c = 'B'
            elseif d.flow_size > 0 then c = '~'
            elseif a.material == material.TREE then c = 'T'
            elseif a.shape == shape.SHRUB then c = '"'
            elseif a.shape == shape.WALL then c = '#'
            elseif a.shape == shape.FLOOR then c = '.'
            elseif a.shape == shape.RAMP then c = '^' end
            row[#row + 1] = c
        end
        rows[#rows + 1] = table.concat(row)
    end
    return table.concat(rows, '\n')
end

local options = {}
local function offer(menu, text, ...) options[#options + 1] = {menu = menu, text = text, cmd = {...}} end

-- further groups of actions, each in its own file; each returns a function that offers what is possible
local more = {}
for _, name in ipairs({'areas', 'dwarves', 'trade', 'orders', 'civic', 'repeat'}) do
    local chunk = assert(loadfile(dfhack.getDFPath() .. '/agent/' .. name .. '.lua'))
    more[#more + 1] = chunk({tile = tile, offer = offer, actions = actions, reply = reply, spot = spot,
        where = where, origin = origin, state = state, diggable = diggable, walkable = walkable,
        usable = usable, options = options, lacking = lacking,
        underground = underground, recipes = recipes, kinds = kinds, kind_list = kind_list, standing = standing,
        save = function() dfhack.persistent.saveSiteData(KEY, state) end})
end
local look_around = assert(loadfile(dfhack.getDFPath() .. '/agent/situation.lua'))({origin = origin, kind_name = kind_name, names = names})

-- Where the game itself keeps each thing: its toolbar and information screens, by their own names.
local screens = {
    dig = {'dig'}, tunnel = {'dig', 'tunnels'}, stairs = {'dig', 'stairs'}, channel = {'dig'}, cancel_digging = {'dig'},
    chop = {'chop trees'}, gather = {'gather plants'}, smooth = {'smooth'}, engrave = {'smooth'},
    farm = {'build', 'workshops', 'farming'}, crop = {'farm plots'}, cancel_building = {'build'},
    zone = {'zones'}, pasture_animals = {'zones'}, location = {'zones', 'locations'}, guildhall = {'zones', 'locations'},
    stockpile = {'stockpiles'}, burrow = {'burrows'}, release = {'burrows'}, things = {'items'},
    kitchen = {'labor', 'kitchen'}, appoint = {'nobles and administrators'},
    slaughter = {'creatures', 'pets and livestock'}, memorial = {'workshop tasks'}, resume = {'build'},
    pull = {'levers'}, link = {'levers'}, haul = {'trade depot', 'move goods'}, buy = {'trade depot', 'trade'},
    wait = {},
}
local FARM_PLOT = 'lay a 3x3 farm plot'
local function as_in_game(o)
    local verb, m = o.cmd[1], o.menu
    if screens[verb] then return screens[verb] end
    if verb == 'job' then return {'labor', 'work details', m[#m]} end
    if verb == 'make' or verb == 'repeat_task' or verb == 'end_repeat' then
        return {'workshop tasks', table.unpack(m, 2)}
    end
    if m[1] == 'military' then return {'squads', table.unpack(m, 2)} end
    return m
end

function actions.look()

    for _, size in ipairs({3, 5, 7, 9}) do
        for depth = 0, -3, -1 do
            local site = find_site(size, depth)
            if site then
                local _, d = tile(site.x, site.y, site.z)
                offer({'dig'}, ('dig a %dx%d room in %s, %s%s'):format(size, size,
                      d.hidden and 'unexplored ground' or site.soil and 'soil' or 'rock',
                      where(site.x, site.y, site.z), site.stairs and ', with stairs down' or ''), 'dig', size, depth)
            end
        end
    end
    local rooms, farm_room = {}, nil
    for i, room in ipairs(state.rooms) do
        local total, done = room.size * room.size, dug(room)
        local plot = plots_in(room)
        local farmed = plot and plot:getType() == df.building_type.FarmPlot
        rooms[#rooms + 1] = ('room %d: %dx%d %s, %s, dug %d of %d%s%s'):format(i, room.size, room.size,
            done == 0 and 'unexplored ground' or room.soil and 'soil' or 'rock', where(room.x, room.y, room.z), done, total,
            done < total and not digging_ordered(room) and ', not marked for digging' or '',
            farmed and ', has a farm plot' or '')
        if spot(room, 3) and room.soil and not farm_room then farm_room = i end
    end
    if farm_room then offer({'fields and woods'}, ('%s in room %d'):format(FARM_PLOT, farm_room), 'farm', farm_room) end
    if spot(nil, 3) then offer({'fields and woods'}, FARM_PLOT .. ' outdoors', 'farm', 0) end
    if #plants(false, 1) > 0 then offer({'fields and woods'}, 'gather plants from 20 shrubs', 'gather') end
    if #plants(true, 1) > 0 then offer({'fields and woods'}, 'fell 5 trees for wood', 'chop') end

    local outside, inside = {}, {}  -- by size: whether open ground exists, and the first room with space
    local function room_for(size)
        for i, room in ipairs(state.rooms) do
            if spot(room, size) then return i end
        end
    end
    local existing = standing()
    local function how_many(key)  -- as a player sees them on the map: {finished, still to be built}
        local done, coming = 0, 0
        for _, b in ipairs(existing[key] or {}) do
            if b:getBuildStage() == b:getMaxBuildStage() then done = done + 1 else coming = coming + 1 end
        end
        return {done, coming}
    end
    for _, key in ipairs(kind_list) do
        local k = kinds[key]
        local width, height = size_of(k)
        local size = math.max(width, height)
        if outside[size] == nil then outside[size] = spot(nil, size) ~= nil end
        local lack = needs(k)
        local note = lack and (' (needs %s)'):format(lack) or ''
        if outside[size] then
            offer({'build', table.unpack(k.menu)}, ('build: %s, outdoors%s'):format(k.label, note), 'build', key, 0)
            options[#options].needs, options[#options].have = lack, how_many(key)
        end
        if inside[size] == nil then inside[size] = room_for(size) or false end
        if inside[size] then
            offer({'build', table.unpack(k.menu)}, ('build: %s, in room %d%s'):format(k.label, inside[size], note),
                  'build', key, inside[size])
            options[#options].needs, options[#options].have = lack, how_many(key)
        end
    end
    local have = standing()
    for _, key in ipairs(kind_list) do
        for _, b in ipairs(have[key] or {}) do
            if b:getBuildStage() == b:getMaxBuildStage() and #b.jobs < 5 then
                for _, r in ipairs(recipes(kinds[key])) do
                    -- the task list, as the game shows it: what is missing is found out by trying
                    offer({'make', 'at the ' .. kinds[key].label, table.unpack(r.menu or {})}, r.said, 'make', key, r.name)
                end
                break
            end
        end
    end
    for _, offer_group in ipairs(more) do offer_group() end
    offer({'wait'}, 'do nothing and wait', 'wait')

    local built = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        local kind = df.building_type[b:getType()]
        for _, key in ipairs(kind_list) do
            local k = kinds[key]
            if b:getType() == k.type and (k.subtype == -1 or b:getSubtype() == k.subtype) then kind = k.label break end
        end
        if kind ~= 'Wagon' and kind ~= 'Stockpile' and kind ~= 'Civzone' then
            -- the name clicking it shows: "Carpenter's Workshop", "Farm Plot"
            local ok, said = pcall(function() return dfhack.df2utf(dfhack.buildings.getName(b)) end)
            if ok and said ~= '' then kind = said end
            local name = kind .. (b:getBuildStage() == b:getMaxBuildStage() and '' or ' (not built yet)')
            built[name] = (built[name] or 0) + 1
        end
    end

    local empty_barrels = 0
    for _, b in ipairs(df.global.world.items.other.BARREL) do
        if usable(b) and not b.flags.in_job and #dfhack.items.getContainedItems(b) == 0 then
            empty_barrels = empty_barrels + 1
        end
    end

    -- the same states the game shows on a dwarf
    local thirsty, hungry = 0, 0
    for _, u in ipairs(dfhack.units.getCitizens()) do
        if u.counters2.thirst_timer >= 25000 then thirsty = thirsty + 1 end
        if u.counters2.hunger_timer >= 50000 then hungry = hungry + 1 end
    end

    for _, o in ipairs(options) do o.menu = as_in_game(o) end
    -- every building the build menu lists, whether or not there is room or material for it now
    local index = {{menu = screens.farm, name = FARM_PLOT}}
    for _, key in ipairs(kind_list) do
        local k = kinds[key]
        local entry = {menu = {'build', table.unpack(k.menu)}, name = k.label}
        if k.group == 'workshop' or k.group == 'furnace' then  -- the task list the game shows for it, in its order
            entry.tasks = {}
            for _, r in ipairs(recipes(k)) do entry.tasks[#entry.tasks + 1] = {r.said, table.unpack(r.menu or {})} end
        end
        index[#index + 1] = entry
    end
    -- food by name under the game's own stock headings: a fish ready to eat is not an unprepared one
    local drinks, foods = {}, {}
    local function under(heading, kind)
        local names = {}
        local n = count(kind, names)
        if n > 0 then foods[#foods + 1] = {heading = heading, names = names} end
        return n
    end
    local drink, meals, raw_food = count('DRINK', drinks), under('Prepared meals', 'FOOD'), 0
    for _, group in ipairs{{'Meat', 'MEAT'}, {'Fish', 'FISH'}, {'Plants', 'PLANT'}, {'Cheese', 'CHEESE'},
                           {'Fruit/leaves', 'PLANT_GROWTH'}} do
        raw_food = raw_food + under(table.unpack(group))
    end
    local unprepared = {}
    local unprepared_fish = count('FISH_RAW', unprepared)  -- not eaten as it is, so in no total
    print(json.encode({
        thirsty = thirsty, hungry = hungry, farms = tend_farms(), situation = look_around(),
        options = options, index = index, rooms = rooms, buildings = built, map = map(),
        named = {drink = drinks, food = foods, unprepared = unprepared},
        unprepared_fish = unprepared_fish,
        stocks = {drink = drink, meals = meals, ['raw food'] = raw_food,
            logs = count('WOOD'), seeds = count('SEEDS'), ['empty barrels'] = empty_barrels,
            beds = count('BED'), tables = count('TABLE'), thrones = count('CHAIR'), doors = count('DOOR'),
            buckets = count('BUCKET')},
    }, {pretty = false}))
end

if args[1] == 'look' then actions.look()
elseif args[1] == 'do' and actions[args[2]] and args[2] ~= 'look' then actions[args[2]](table.unpack(args, 3))
else reply(false, 'unknown action') end
