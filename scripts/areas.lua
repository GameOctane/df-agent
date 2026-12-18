-- More digging, zones and stockpiles for the overseer. Loaded by overseer.lua.
-- Names only, as in the game's menus: no advice.
local env = ...
local tile, offer, actions, reply, spot, where = env.tile, env.offer, env.actions, env.reply, env.spot, env.where
local options = env.options
local origin, state, shape = env.origin, env.state, df.tiletype_shape
local quickfort = reqscript('quickfort')

local directions = {north = {0, -1}, south = {0, 1}, west = {-1, 0}, east = {1, 0}}

local function mark(x, y, z, kind)
    local _, d = tile(x, y, z)
    d.dig = df.tile_dig_designation[kind]
    dfhack.maps.getTileBlock(x, y, z).flags.designated = true
end

local function reachable_floor(x, y, z)
    local a, d, occupancy = tile(x, y, z)
    return a and a.shape == shape.FLOOR and occupancy.building == 0 and not d.hidden and env.walkable(x, y, z)
end

local function nearest(z, test)
    local maxx, maxy = dfhack.maps.getTileSize()
    for r = 0, 60 do
        for dy = -r, r do
            for dx = -r, r do
                local x, y = origin.x + dx, origin.y + dy
                if math.max(math.abs(dx), math.abs(dy)) == r and x > 1 and y > 1 and x < maxx - 2 and y < maxy - 2 then
                    local found = test(x, y, z)
                    if found then return found end
                end
            end
        end
    end
end

local function tunnel_site(direction, depth)
    local step = directions[direction]
    return nearest(origin.z + depth, function(x, y, z)
        local from, d = tile(x, y, z)
        if from and from.shape ~= shape.WALL and not d.hidden and env.walkable(x, y, z)
                and env.diggable(x + step[1], y + step[2], z) then
            return {x = x + step[1], y = y + step[2], z = z, step = step}
        end
    end)
end

function actions.tunnel(direction, depth)
    local site = tunnel_site(direction, math.tointeger(tonumber(depth)))
    if not site then return reply(false, 'nowhere to start that tunnel') end
    local n = 0
    while n < 10 and env.diggable(site.x + site.step[1] * n, site.y + site.step[2] * n, site.z) do
        mark(site.x + site.step[1] * n, site.y + site.step[2] * n, site.z, 'Default')
        n = n + 1
    end
    reply(true, ('marked a tunnel of %d tiles'):format(n))
end

local function stair_site(depth)
    return nearest(origin.z + depth, function(x, y, z)
        if reachable_floor(x, y, z) and env.diggable(x, y, z - 1) then return {x = x, y = y, z = z} end
    end)
end

function actions.stairs(depth)
    local s = stair_site(math.tointeger(tonumber(depth)))
    if not s then return reply(false, 'nowhere to dig stairs there') end
    mark(s.x, s.y, s.z, 'DownStair')
    mark(s.x, s.y, s.z - 1, 'UpStair')
    reply(true, 'marked stairs down one level')
end

function actions.channel()
    local x, y, z = spot(nil, 3)
    if not x then return reply(false, 'no open ground') end
    for dy = 0, 2 do for dx = 0, 2 do mark(x + dx, y + dy, z, 'Channel') end end
    reply(true, 'marked a 3x3 channel')
end

-- The stone of a room still to be smoothed (1) or, once smooth, engraved (2). Smoothing a smooth wall
-- would carve it into a fortification.
local function surfaces(room, kind)
    local found, done = {}, {}
    if kind == 2 then
        for _, e in ipairs(df.global.world.event.engravings) do done[e.pos.x .. ',' .. e.pos.y .. ',' .. e.pos.z] = true end
    end
    for y = room.y - 1, room.y + room.size do
        for x = room.x - 1, room.x + room.size do
            local a, d = tile(x, y, room.z)
            if a and not d.hidden and d.smooth == 0 and (a.material == df.tiletype_material.STONE
                    or a.material == df.tiletype_material.MINERAL) and (a.shape == shape.WALL or a.shape == shape.FLOOR) then
                local smooth = a.special == df.tiletype_special.SMOOTH
                if kind == 1 and not smooth or kind == 2 and smooth and not done[x .. ',' .. y .. ',' .. room.z] then
                    found[#found + 1] = {x, y, d}
                end
            end
        end
    end
    return found
end

local function surface(number, kind, word)
    local room = state.rooms[tonumber(number)]
    if not room then return reply(false, 'no such room') end
    local found = surfaces(room, kind)
    for _, t in ipairs(found) do
        t[3].smooth = kind
        dfhack.maps.getTileBlock(t[1], t[2], room.z).flags.designated = true
    end
    reply(#found > 0, #found > 0 and ('marked %d tiles to %s'):format(#found, word) or 'nothing there to ' .. word)
end
function actions.smooth(number) surface(number, 1, 'smooth') end
function actions.engrave(number) surface(number, 2, 'engrave') end

local zones = {  -- label: the zones menu's name
    {'meeting_area', 'm', label = 'Meeting Area'}, {'bedroom', 'b', label = 'Bedroom'},
    {'dining_hall', 'h', label = 'Dining Hall'}, {'pasture', 'n', label = 'Pen/Pasture'},
    {'pit_or_pond', 'p', label = 'Pit/Pond'}, {'water_source', 'w', water = true, label = 'Water Source'},
    {'dungeon', 'j', label = 'Dungeon'}, {'fishing_area', 'f', water = true, label = 'Fishing'},
    {'sand_collection', 's', label = 'Sand'}, {'office', 'o', label = 'Office'},
    {'dormitory', 'D', label = 'Dormitory'}, {'barracks', 'B', label = 'Barracks'},
    {'archery_range', 'a', label = 'Archery Range'}, {'garbage_dump', 'd', label = 'Garbage Dump'},
    {'animal_training', 't', label = 'Animal Training'}, {'tomb', 'T', label = 'Tomb'},
    {'gather_fruit', 'g', label = 'Gather Fruit'}, {'clay_collection', 'c', label = 'Clay'},
}
local piles = {
    {'animals', 'a'}, {'food', 'f'}, {'furniture', 'u'}, {'coins', 'n'}, {'corpses', 'y'}, {'refuse', 'r'},
    {'stone', 's'}, {'wood', 'w'}, {'gems', 'e'}, {'bars_and_blocks', 'b'}, {'cloth', 'h'}, {'leather', 'l'},
    {'ammo', 'z'}, {'sheets', 'S'}, {'finished_goods', 'g'}, {'weapons', 'p'}, {'armor', 'd'},
}

local function beside_water()
    return nearest(origin.z, function(x, y, z)
        if not reachable_floor(x, y, z) then return end
        for _, step in pairs(directions) do
            for level = z, z - 1, -1 do
                local a, d = tile(x + step[1], y + step[2], level)
                if a and not d.hidden and d.flow_size > 0 and d.liquid_type == false then return {x, y, z} end
            end
        end
    end)
end

local function find(list, name)
    for _, entry in ipairs(list) do if entry[1] == name then return entry end end
end

-- x, y, z, width: a whole room, or open ground
local function ground(number, size, water)
    local room = state.rooms[tonumber(number)]
    if room then return room.x, room.y, room.z, room.size end
    if water then
        local s = beside_water()
        if s then return s[1], s[2], s[3], 1 end
        return
    end
    local x, y, z = spot(nil, size)
    return x, y, z, size
end

local function place(mode, letter, x, y, z, width)
    local ok, stats = pcall(quickfort.apply_blueprint, {mode = mode, pos = xyz2pos(x, y, z),
        data = width > 1 and ('%s(%dx%d)'):format(letter, width, width) or letter})
    if not ok then return false end
    for key, stat in pairs(stats) do
        if (key == 'zone_designated' or key == 'place_designated') and stat.value > 0 then return true end
    end
    return false
end

function actions.zone(name, number)
    local z_ = find(zones, name)
    if not z_ then return reply(false, 'no such zone') end
    local x, y, z, width = ground(number, z_.size or 3, z_.water)
    if not x then return reply(false, 'no place for it') end
    local ok = place('zone', z_[2], x, y, z, width)
    reply(ok, ok and ('marked out: ' .. z_.label) or 'could not mark that there')
end

function actions.stockpile(name, number)
    local p = find(piles, name)
    if not p then return reply(false, 'no such stockpile') end
    local x, y, z, width = ground(number, 3)
    if not x then return reply(false, 'no place for it') end
    local ok = place('place', p[2], x, y, z, width)
    reply(ok, ok and ('laid out a stockpile for ' .. name:gsub('_', ' ')) or 'could not lay it out there')
end

local function pastures()
    local found = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.Civzone and b.type == df.civzone_type.Pen then found[#found + 1] = b end
    end
    return found
end

local function loose_animals()
    local found = {}
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isAlive(u) and dfhack.units.isTame(u) and dfhack.units.isFortControlled(u)
                and not dfhack.units.isCitizen(u)
                and not dfhack.units.getGeneralRef(u, df.general_ref_type.BUILDING_CIVZONE_ASSIGNED) then
            found[#found + 1] = u
        end
    end
    return found
end

function actions.pasture_animals()
    local pen = pastures()[1]
    if not pen then return reply(false, 'no pasture') end
    local animals = loose_animals()
    for _, u in ipairs(animals) do
        u.general_refs:insert('#', {new = df.general_ref_building_civzone_assignedst, building_id = pen.id})
        pen.assigned_units:insert('#', u.id)
    end
    reply(#animals > 0, ('put %d animals in the pasture'):format(#animals))
end

return function()  -- what is possible right now
    for depth = 0, -3, -1 do
        for _, direction in ipairs({'north', 'south', 'west', 'east'}) do
            local s = tunnel_site(direction, depth)
            if s then offer({'dig', 'tunnels'}, ('tunnel %s, %s'):format(direction, where(s.x, s.y, s.z)), 'tunnel', direction, depth) end
        end
        local s = stair_site(depth)
        if s then offer({'dig', 'stairs'}, 'stairs down from ' .. where(s.x, s.y, s.z), 'stairs', depth) end
    end
    if spot(nil, 3) then offer({'dig'}, 'channel out a 3x3 patch outdoors', 'channel') end

    local free  -- the first finished room with nothing in the way
    for i, room in ipairs(state.rooms) do
        local a = tile(room.x, room.y, room.z)
        local used = dfhack.buildings.findAtTile(room.x, room.y, room.z)
        if a and a.shape == shape.FLOOR then
            if not used and not free then free = i end
            if #surfaces(room, 1) > 0 then offer({'dig', 'smooth and engrave'}, 'smooth the stone of room ' .. i, 'smooth', i) end
            if #surfaces(room, 2) > 0 then offer({'dig', 'smooth and engrave'}, 'engrave room ' .. i, 'engrave', i) end
            break
        end
    end
    local water = beside_water() ~= nil
    for _, z_ in ipairs(zones) do
        local label = z_.label
        if z_.water and water or not z_.water and spot(nil, z_.size or 3) then offer({'areas', 'zones'}, ('zone: %s, outdoors'):format(label), 'zone', z_[1], 0) end
        if z_.water and not water then  -- the game lists these always; marking one needs water beside it
            offer({'areas', 'zones'}, ('zone: %s, outdoors (needs water beside it)'):format(label), 'zone', z_[1], 0)
            options[#options].needs = 'water beside it'
        end
        if free and not z_.water then
            offer({'areas', 'zones'}, ('zone: %s, in room %d'):format(label, free), 'zone', z_[1], free)
        end
    end
    for _, p in ipairs(piles) do
        local label = p[1]:gsub('_', ' ')
        if spot(nil, 3) then offer({'areas', 'stockpiles'}, ('stockpile: %s, outdoors'):format(label), 'stockpile', p[1], 0) end
        if free then offer({'areas', 'stockpiles'}, ('stockpile: %s, in room %d'):format(label, free), 'stockpile', p[1], free) end
    end
    if #pastures() > 0 and #loose_animals() > 0 then
        offer({'areas'}, 'put the loose animals in the pasture', 'pasture_animals')
    end
end
