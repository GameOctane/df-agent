-- For the stream's symbol key: one on-screen example of each kind of thing, as "column row name".
-- Creatures move, so they get their symbol and colour too: "column row name xCOUNT|symbol colour".
-- Column and row are tiles from the top left of the game window, so the picture can be cut out.
local gps = df.global.gps
local wx, wy, z = df.global.window_x, df.global.window_y, df.global.window_z
-- the part of the screen the stream shows (432x304 pixels in the middle of 1600x1200)
local left, right = 584 // gps.tile_pixel_x + 1, 1016 // gps.tile_pixel_x - 1
local top, bottom = 448 // gps.tile_pixel_y + 1, 752 // gps.tile_pixel_y - 1
local found, taken = {}, {}
-- Ten lines at most, shared out so a crowd of animals cannot push the land off the key.
local CREATURE, THING, LAND = 1, 2, 3
local SLOTS, SHARE = 10, {[CREATURE] = 5, [THING] = 1, [LAND] = 4}

local function shown(x, y)
    return x - wx >= left and x - wx < right and y - wy >= top and y - wy < bottom
end

local function spot(x, y, uz) return x .. ',' .. y .. ',' .. (uz or z) end

-- one example per name; a lower "best" is a clearer one
local function add(group, rank, name, x, y, best)
    local e = found[name]
    if not e then
        e = {group = group, rank = rank, name = name, count = 0, colours = {}}
        found[name] = e
    end
    best = best or 1
    if not e.best or best < e.best then e.best, e.col, e.row = best, x - wx, y - wy end
    return e
end

for _, u in ipairs(df.global.world.units.active) do
    local x, y, uz = dfhack.units.getPosition(u)
    local ghost = dfhack.units.isGhost(u)  -- a ghost does not count as alive
    if x and (ghost or dfhack.units.isAlive(u)) and not dfhack.units.isHidden(u) then
        taken[spot(x, y, uz)] = true
        if uz == z and shown(x, y) then
            local raw = df.global.world.raws.creatures.all[u.race]
            local tile = raw.creature_tile % 256
            local symbol = (tile == 1 or tile == 2) and 'smiley' or dfhack.df2utf(string.char(tile))
            -- the game colours by profession: puppies and calves are red, say
            local colour = dfhack.units.getProfessionColor(u)
            local name, rank = dfhack.units.getRaceReadableName(u), 3
            if ghost then name, rank = 'ghost', 2
            elseif dfhack.units.isCitizen(u) then name, rank, symbol, colour = 'dwarf', 1, 'smiley', 14
            elseif dfhack.units.isDanger(u) then rank = 0
            elseif dfhack.units.isBaby(u) or dfhack.units.isChild(u) then
                local young = raw.general_child_name[0]
                if young ~= '' then name = young end
            end
            local e = add(CREATURE, rank, name, x, y)
            e.count, e.symbol = e.count + 1, symbol
            e.colours[colour] = (e.colours[colour] or 0) + 1
        end
    end
end

-- Things lying on the ground (logs, plants, barrels...). A tile holding two kinds shows only
-- one of them, so it is no good as an example of either.
local kinds = {WOOD = 'log', BOULDER = 'stone', PLANT = 'plant', PLANT_GROWTH = 'fruit', BARREL = 'barrel',
               BIN = 'bin', SEEDS = 'seeds', FOOD = 'meal', DRINK = 'drink', MEAT = 'meat', FISH = 'fish',
               REMAINS = 'remains', CORPSE = 'corpse', CORPSEPIECE = 'body part', BED = 'bed', TOOL = 'tool'}
local lying = {}
for _, item in ipairs(df.global.world.items.other.IN_PLAY) do
    local p = item.pos
    if item.flags.on_ground and p.z == z and shown(p.x, p.y) then
        local key, name = spot(p.x, p.y), kinds[df.item_type[item:getType()]] or false
        if not lying[key] then lying[key] = {name = name, x = p.x, y = p.y}
        elseif lying[key].name ~= name then lying[key].name = false end
    end
end

for _, b in ipairs(df.global.world.buildings.all) do
    local kind = df.building_type[b:getType()]
    if b.z == z and b:getBuildStage() >= b:getMaxBuildStage() then
        local name = kind == 'Workshop' and ({Carpenters = 'carpenter', Masons = 'mason'})[df.workshop_type[b.type]]
            or kind == 'Workshop' and (df.workshop_type[b.type] or 'workshop'):lower()
            or ({FarmPlot = 'farm plot', Bed = 'bed', Table = 'table', Chair = 'chair', Door = 'door'})[kind]
        local function clear(x, y)
            return shown(x, y) and not taken[spot(x, y)] and not lying[spot(x, y)]
        end
        if name and kind == 'FarmPlot' then  -- every tile of a plot looks alike
            for y = b.y1, b.y2 do
                for x = b.x1, b.x2 do
                    if clear(x, y) then add(THING, 1, name, x, y) end
                end
            end
        -- a workshop is known by its middle: with a creature standing there, leave it out
        elseif name and clear(b.centerx, b.centery) then add(THING, 1, name, b.centerx, b.centery) end
    end
end

for key, i in pairs(lying) do
    if i.name and not taken[key] then
        local _, occupancy = dfhack.maps.getTileFlags(i.x, i.y, z)
        if occupancy.building == 0 then add(THING, 2, i.name, i.x, i.y, i.y * 1000 + i.x) end
    end
end

local shape, material = df.tiletype_shape, df.tiletype_material
-- what is at a tile; open air is followed down, since water far below still shows
local function land(x, y)
    for depth = 0, 10 do
        local lz = z - depth
        local tt = dfhack.maps.getTileType(x, y, lz)
        if not tt then return end
        local d, occupancy = dfhack.maps.getTileFlags(x, y, lz)
        if d.hidden or taken[spot(x, y, lz)] or occupancy.building ~= 0 or occupancy.item then return end
        local a = df.tiletype.attrs[tt]
        if d.flow_size > 0 then
            if d.liquid_type then return 0, 'magma', depth end
            return 1, 'water', depth
        elseif a.material == material.FROZEN_LIQUID then return 1, 'ice', depth
        elseif a.shape == shape.EMPTY or a.shape == shape.RAMP_TOP then -- look further down
        elseif depth > 0 then return
        elseif a.material == material.TREE then return 2, 'tree', a.shape == shape.WALL and 0 or 1  -- the trunk
        elseif a.shape == shape.WALL then return 3, 'wall', a.material == material.SOIL and 1 or 0
        elseif a.shape == shape.STAIR_DOWN or a.shape == shape.STAIR_UP or a.shape == shape.STAIR_UPDOWN then
            return 4, 'stairs', 0
        elseif a.shape == shape.RAMP then return 5, 'slope', 0
        elseif a.shape == shape.SHRUB then return 6, 'shrub', 0
        elseif a.shape == shape.BOULDER then return 7, 'boulder', 0
        elseif a.shape == shape.FLOOR and a.material == material.GRASS_LIGHT then return 8, 'grass', 0
        else return end
    end
end

for row = top, bottom - 1 do
    for col = left, right - 1 do
        local x, y = wx + col, wy + row
        local rank, name, best = land(x, y)
        if name then add(LAND, rank, name, x, y, best) end
    end
end

-- each group's lines, most important first and then the most numerous
local groups = {{}, {}, {}}
for _, e in pairs(found) do table.insert(groups[e.group], e) end
for _, g in ipairs(groups) do
    table.sort(g, function(p, q)
        if p.rank ~= q.rank then return p.rank < q.rank end
        if p.count ~= q.count then return p.count > q.count end
        return p.name < q.name
    end)
end
-- first each group's share, then whatever is left over, creatures first
local take, free = {}, SLOTS
for i, g in ipairs(groups) do
    take[i] = math.min(#g, SHARE[i])
    free = free - take[i]
end
for i, g in ipairs(groups) do
    local more = math.min(#g - take[i], free)
    take[i], free = take[i] + more, free - more
end

for i, g in ipairs(groups) do
    for n = 1, take[i] do
        local e = g[n]
        local line = ('%d %d %s'):format(e.col, e.row, dfhack.df2utf(e.name))
        if e.group == CREATURE then
            local colour, most = 7, 0
            for c, times in pairs(e.colours) do
                if times > most or times == most and c < colour then colour, most = c, times end
            end
            if e.count > 1 then line = line .. ' x' .. e.count end
            line = line .. '|' .. e.symbol .. ' ' .. colour
        end
        print(line)
    end
end
