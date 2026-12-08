-- For the stream's symbol key: one on-screen example of each kind of thing, as "column row name".
-- Creatures move, so they get their symbol and colour too: "column row name|symbol colour".
-- Column and row are tiles from the top left of the game window, so the picture can be cut out.
local gps = df.global.gps
local wx, wy, z = df.global.window_x, df.global.window_y, df.global.window_z
-- the part of the screen the stream shows (432x304 pixels in the middle of 1600x1200)
local left, right = 584 // gps.tile_pixel_x + 1, 1016 // gps.tile_pixel_x - 1
local top, bottom = 448 // gps.tile_pixel_y + 1, 752 // gps.tile_pixel_y - 1
local found, taken = {}, {}

local function shown(x, y)
    return x - wx >= left and x - wx < right and y - wy >= top and y - wy < bottom
end

local function add(rank, name, x, y, extra)
    if not found[name] then found[name] = {rank = rank, name = name, col = x - wx, row = y - wy, extra = extra} end
end

for _, u in ipairs(df.global.world.units.active) do
    local x, y, uz = dfhack.units.getPosition(u)
    if x and uz == z and shown(x, y) and dfhack.units.isAlive(u) and not dfhack.units.isHidden(u) then
        taken[x .. ',' .. y] = true
        if dfhack.units.isCitizen(u) then add(1, 'dwarf', x, y, 'smiley 14')
        else
            local raw = df.global.world.raws.creatures.all[u.race]
            local symbol = dfhack.df2utf(string.char(raw.creature_tile % 256))
            add(dfhack.units.isDanger(u) and 0 or 2, dfhack.units.getRaceReadableName(u), x, y,
                symbol .. ' ' .. (raw.color[0] + 8 * raw.color[2]))
        end
    end
end

for _, b in ipairs(df.global.world.buildings.all) do
    local kind = df.building_type[b:getType()]
    if b.z == z and shown(b.centerx, b.centery) then
        local name = kind == 'Workshop' and ({Carpenters = 'carpenter', Masons = 'mason'})[df.workshop_type[b.type]]
            or kind == 'Workshop' and (df.workshop_type[b.type] or 'workshop'):lower()
            or ({FarmPlot = 'farm plot', Bed = 'bed', Table = 'table', Chair = 'chair', Door = 'door'})[kind]
        if name then add(3, name, b.centerx, b.centery) end
    end
end

-- things lying on the ground (logs, plants, barrels...)
local kinds = {WOOD = 'log', BOULDER = 'stone', PLANT = 'plant', PLANT_GROWTH = 'fruit', BARREL = 'barrel',
               BIN = 'bin', SEEDS = 'seeds', FOOD = 'meal', DRINK = 'drink', MEAT = 'meat', FISH = 'fish',
               REMAINS = 'remains', CORPSE = 'corpse', CORPSEPIECE = 'body part', BED = 'bed', TOOL = 'tool'}
for _, item in ipairs(df.global.world.items.other.IN_PLAY) do
    if item.flags.on_ground and item.pos.z == z and shown(item.pos.x, item.pos.y)
            and not taken[item.pos.x .. ',' .. item.pos.y] then
        local name = kinds[df.item_type[item:getType()]]
        if name then add(4, name, item.pos.x, item.pos.y) end
    end
end

local shape, material = df.tiletype_shape, df.tiletype_material
for row = top, bottom - 1 do
    for col = left, right - 1 do
        local x, y = wx + col, wy + row
        local tt = dfhack.maps.getTileType(x, y, z)
        local d, occupancy = dfhack.maps.getTileFlags(x, y, z)
        if tt and not d.hidden and not taken[x .. ',' .. y] and occupancy.building == 0 and not occupancy.item then
            local a = df.tiletype.attrs[tt]
            if d.flow_size > 0 then add(4, d.liquid_type and 'magma' or 'water', x, y)
            elseif a.material == material.TREE then add(5, 'tree', x, y)
            elseif a.shape == shape.SHRUB then add(5, 'shrub', x, y)
            elseif a.shape == shape.STAIR_DOWN or a.shape == shape.STAIR_UP or a.shape == shape.STAIR_UPDOWN then
                add(4, 'stairs', x, y)
            elseif a.shape == shape.RAMP then add(6, 'slope', x, y)
            elseif a.shape == shape.BOULDER then add(7, 'boulder', x, y)
            elseif a.shape == shape.WALL then add(6, a.material == material.SOIL and 'soil wall' or 'rock wall', x, y)
            elseif a.shape == shape.FLOOR and a.material == material.GRASS_LIGHT then add(8, 'grass', x, y)
            end
        end
    end
end

local list = {}
for _, e in pairs(found) do list[#list + 1] = e end
table.sort(list, function(p, q) if p.rank ~= q.rank then return p.rank < q.rank end return p.name < q.name end)
for i = 1, math.min(#list, 10) do
    local e = list[i]
    print(('%d %d %s'):format(e.col, e.row, dfhack.df2utf(e.name)) .. (e.extra and '|' .. e.extra or ''))
end
