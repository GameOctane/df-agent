-- Choose what to look at. Moves only the camera, never the game. Prints a short caption.
-- Arguments: the menu the overseer has open while it thinks, and the order it last gave (both optional).
-- First an incident with a known place, otherwise take turns between the levels dwarves are on.
-- Call every few seconds.
local focus_menu, last_order = ...
local HOLD, TOUR = 3, 4  -- calls to stay on an incident, and on a level
local citizens = dfhack.units.getCitizens()
if #citizens == 0 then return end

local cam = _G.df_agent_camera
local reports = df.global.world.status.reports
if not cam then
    cam = {seen = #reports > 0 and reports[#reports - 1].id or -1, hold = 0, turn = 0, calls = TOUR,
           ground = citizens[1].pos.z}
    _G.df_agent_camera = cam
end

local function depth(z)
    local d = z - cam.ground
    return d == 0 and 'Ground level' or ('%d %s %s'):format(math.abs(d), math.abs(d) == 1 and 'level' or 'levels', d < 0 and 'below' or 'above')
end

local function look(pos, caption, even_in_air)
    -- never follow into mid-air (a bird overhead shows only empty sky)
    local tt = dfhack.maps.getTileType(pos)
    if not tt or (not even_in_air and df.tiletype.attrs[tt].shape == df.tiletype_shape.EMPTY) then return end
    dfhack.gui.revealInDwarfmodeMap(pos, true, false)
    cam.centre = {x = pos.x, y = pos.y, z = pos.z}
    cam.caption = depth(pos.z) .. ': ' .. caption
end

-- newest announcement with a place; job cancellations and sparring are noise
local incident
for i = #reports - 1, 0, -1 do
    local r = reports[i]
    if r.id <= cam.seen then break end
    local text = dfhack.df2utf(r.text)
    if r.pos.x >= 0 and not text:find('cancels ') and not r.flags.continuation then incident = {r = r, text = text} break end
end
if #reports > 0 then cam.seen = reports[#reports - 1].id end

-- buildings finished since the last call (the first call only takes note of what exists)
local function name_of(b)
    local kind = df.building_type[b:getType()]
    if kind == 'Civzone' then
        local zone = df.civzone_type[b.type] or ''
        return ({DiningHall = 'dining hall', Bedroom = 'bedroom', Office = 'office', Tomb = 'tomb',
                 Dormitory = 'dormitory', MeetingHall = 'meeting hall'})[zone]
    end
    if kind == 'Stockpile' then return nil end
    if kind == 'Workshop' then return (df.workshop_type[b.type] or 'new'):lower() .. ' workshop' end
    return (kind:gsub('(%l)(%u)', '%1 %2')):lower()
end

local first = not cam.built
cam.built = cam.built or {}
local new_building
for _, b in ipairs(df.global.world.buildings.all) do
    if not cam.built[b.id] and b:getBuildStage() >= b:getMaxBuildStage() then
        cam.built[b.id] = true
        local name = not first and name_of(b)
        if name then new_building = {pos = xyz2pos(b.centerx, b.centery, b.z), name = name} end
    end
end

-- creatures: newly named ones first, then newborn or newly arrived animals and visible wildlife
cam.units, cam.names = cam.units or {}, cam.names or {}
local named, animal
for _, u in ipairs(df.global.world.units.active) do
    if dfhack.units.isAlive(u) and not dfhack.units.isHidden(u) then
        local pos = xyz2pos(dfhack.units.getPosition(u))
        local nick = u.name.nickname
        if nick ~= '' and cam.names[u.id] ~= nick then
            cam.names[u.id] = nick
            if not first then named = {pos = pos, text = 'Meet ' .. dfhack.df2utf(dfhack.units.getReadableName(u))} end
        end
        if not cam.units[u.id] then
            cam.units[u.id] = true
            local race = dfhack.units.getRaceReadableName(u)
            if not first and dfhack.units.isAnimal(u) then
                if dfhack.units.isFortControlled(u) then
                    animal = {pos = pos, text = (dfhack.units.isBaby(u) or dfhack.units.isChild(u)) and ('Born: ' .. race) or ('New to the fort: ' .. race)}
                end
            end
        end
    end
end

-- Danger beats everything: a beast or enemy newly in sight, or close to a dwarf. Followed even when flying.
cam.dangers = cam.dangers or {}
local danger, nearest
for _, u in ipairs(df.global.world.units.active) do
    if dfhack.units.isAlive(u) and dfhack.units.isDanger(u) and not dfhack.units.isHidden(u)
            and not u.flags1.caged and not dfhack.units.isCitizen(u) then
        local pos = xyz2pos(dfhack.units.getPosition(u))
        local distance = math.huge
        for _, c in ipairs(citizens) do
            distance = math.min(distance, math.abs(c.pos.x - pos.x) + math.abs(c.pos.y - pos.y)
                                          + 5 * math.abs(c.pos.z - pos.z))
        end
        local new = not cam.dangers[u.id]
        cam.dangers[u.id] = true
        if (new or distance <= 15) and (not nearest or distance < nearest) then
            nearest = distance
            danger = {pos = pos, text = (distance <= 3 and 'ATTACK: ' or 'DANGER: ')
                      .. dfhack.df2utf(dfhack.units.getReadableName(u))}
        end
    end
end

-- ---- where the overseer has its mind -----------------------------------------------------------

local state = dfhack.persistent.getSiteData('df-agent/overseer') or {}
local rooms = state.rooms or {}

local function shown(pos)  -- an undiscovered place is a black screen
    local d = dfhack.maps.getTileFlags(pos)
    return d and not d.hidden
end

local function room_place(i, label)
    local r = rooms[i]
    if not r then return end
    local half = r.size // 2
    for _, at in ipairs({{half, half}, {0, 0}, {-1, half}, {half, -1}}) do
        local pos = xyz2pos(r.x + at[1], r.y + at[2], r.z)
        if shown(pos) then return {pos = pos, text = label or 'room ' .. i} end
    end
end

local function places(wanted)  -- buildings the overseer may be thinking about
    local found = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        local kind = df.building_type[b:getType()]
        if wanted[kind] then
            local pos = xyz2pos(b.centerx, b.centery, b.z)
            if shown(pos) then found[#found + 1] = {pos = pos, text = name_of(b) or kind:lower()} end
        end
    end
    return found
end

local function all_rooms()
    local found = {}
    for i = #rooms, 1, -1 do found[#found + 1] = room_place(i) end
    return found
end

local function sights()  -- the whole fort, one thing at a time
    local found = all_rooms()
    for _, p in ipairs(places({Workshop = true, FarmPlot = true, TradeDepot = true})) do found[#found + 1] = p end
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isAlive(u) and not dfhack.units.isHidden(u)
                and (dfhack.units.isCitizen(u) or u.name.nickname ~= '') then
            found[#found + 1] = {pos = xyz2pos(dfhack.units.getPosition(u)),
                                 text = dfhack.df2utf(dfhack.units.getReadableName(u))}
        end
    end
    return found
end

local wanted_for = {
    workshops = {Workshop = true}, farming = {FarmPlot = true, Workshop = true}, furnaces = {Furnace = true, Workshop = true},
    ['workshop tasks'] = {Workshop = true}, ['farm plots'] = {FarmPlot = true}, stockpiles = {Stockpile = true},
    zones = {Civzone = true},
}

local function targets(menu)
    local found = wanted_for[menu] and places(wanted_for[menu]) or {}
    if #found == 0 and menu ~= '' then found = all_rooms() end
    if #found == 0 then return sights(), false end  -- nothing to do with that menu: just look about
    return found, menu ~= ''

end

local function ordered_place(order)  -- the spot an order names, if it names one
    local number = tonumber(order:match('room (%d+)'))
    if number then return room_place(number) end
    if order:find('%d+ dig a ') then return room_place(#rooms) end
end

local function show(place, caption)
    look(place.pos, caption .. place.text)
end

local paused = df.global.pause_state
local fresh_order = last_order and last_order ~= '' and cam.order ~= last_order
local order_place = fresh_order and ordered_place(last_order)
if fresh_order then cam.order = last_order end

if danger then
    cam.hold, cam.calls = HOLD, TOUR
    look(danger.pos, danger.text, true)
elseif named then
    cam.hold, cam.calls = HOLD, TOUR
    look(named.pos, named.text)
elseif animal and not incident and not new_building and cam.hold == 0 then
    cam.hold, cam.calls = HOLD, TOUR
    look(animal.pos, animal.text)
elseif new_building and not incident then
    cam.hold, cam.calls = HOLD, TOUR
    look(new_building.pos, 'Newly built: ' .. new_building.name)
elseif incident then
    -- a body being found is worth a glance, not a vigil
    cam.hold, cam.calls = incident.text:find('has been found') and 0 or HOLD, TOUR
    look(xyz2pos(incident.r.pos.x, incident.r.pos.y, incident.r.pos.z), incident.text)
elseif order_place then
    cam.hold, cam.calls = HOLD, TOUR
    show(order_place, 'The overseer ordered work in ')
elseif paused and cam.hold == 0 then  -- nothing moves while it thinks: look where its mind is, or sightsee
    local menu = focus_menu or ''
    cam.calls = cam.calls + 1
    if cam.calls >= TOUR or cam.menu ~= menu then
        cam.calls, cam.turn, cam.menu = 0, cam.turn + 1, menu
        local list, on_topic = targets(menu)
        if #list > 0 then
            show(list[(cam.turn - 1) % #list + 1], on_topic and ('In the %s menu: '):format(menu) or 'Looking around: ')
        end
    end
elseif cam.hold > 0 then
    cam.hold = cam.hold - 1
else
    cam.calls = cam.calls + 1
    if cam.calls >= TOUR then
        cam.calls, cam.turn = 0, cam.turn + 1
        local levels, order = {}, {}
        for _, u in ipairs(citizens) do
            local z = u.pos.z
            if not levels[z] then levels[z] = {}; order[#order + 1] = z end
            table.insert(levels[z], u)
        end
        table.sort(order, function(a, b) return #levels[a] > #levels[b] end)
        -- stay with the crowd: other levels only if they hold a fair share, never a lone wanderer
        local enough = math.max(2, #levels[order[1]] // 2)
        while #order > 1 and #levels[order[#order]] < enough do table.remove(order) end
        local group = levels[order[(cam.turn - 1) % #order + 1]]
        -- the dwarf with the most neighbours; when several tie (all scattered), take turns
        local best, most = {}, 0
        for _, a in ipairs(group) do
            local n = 0
            for _, b in ipairs(group) do
                if math.abs(a.pos.x - b.pos.x) <= 10 and math.abs(a.pos.y - b.pos.y) <= 6 then n = n + 1 end
            end
            if n > most then best, most = {a}, n elseif n == most then best[#best + 1] = a end
        end
        best = best[(cam.turn - 1) // #order % #best + 1]
        look(xyz2pos(best.pos.x, best.pos.y, best.pos.z), ('%d %s here'):format(most, most == 1 and 'dwarf' or 'dwarves'))
    end
end
print(cam.caption or '')
