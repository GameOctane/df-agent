-- Which creature symbols are on screen right now, one "symbol  name" per line.
local cam = _G.df_agent_camera
local centre = cam and cam.centre
if not centre then return end
local cx, cy, z = centre.x, centre.y, centre.z
local found, order = {}, {}
for _, u in ipairs(df.global.world.units.active) do
    if dfhack.units.isAlive(u) and not dfhack.units.isHidden(u) then
        local x, y, uz = dfhack.units.getPosition(u)
        -- the stream shows the middle of the view: about 71 by 24 tiles
        if uz == z and math.abs(x - cx) <= 35 and math.abs(y - cy) <= 12 then
            local raw = df.global.world.raws.creatures.all[u.race]
            local tile = raw.creature_tile
            local symbol = (tile == 1 or tile == 2) and '\u{263A}' or dfhack.df2utf(string.char(tile))
            local name = dfhack.units.isCitizen(u) and 'your dwarves' or raw.name[0]
            if dfhack.units.isCitizen(u) then symbol = '\u{263A}' end
            if not found[symbol] then found[symbol] = {}; order[#order + 1] = symbol end
            local names = found[symbol]
            local seen = false
            for _, n in ipairs(names) do seen = seen or n == name end
            if not seen and #names < 3 then names[#names + 1] = name end
        end
    end
end
table.sort(order, function(a, b) if a == '\u{263A}' then return true elseif b == '\u{263A}' then return false end return a < b end)
for i = 1, math.min(#order, 7) do print(order[i] .. '  ' .. table.concat(found[order[i]], ', ')) end
