-- The rarer things a player can do: locations, forbidding and dumping, the kitchen, crops,
-- levers and burrows. Loaded by overseer.lua. Names only: no advice.
local env = ...
local offer, actions, reply, options = env.offer, env.actions, env.reply, env.options
local state, spot, save = env.state, env.spot, env.save
local utils = require('utils')
local quickfort = reqscript('quickfort')

local function lacks(text, reason)  -- shown as in the game, and no rule or step may use it while so
    options[#options].needs = reason
    return text
end

local function complete(b) return b:getBuildStage() == b:getMaxBuildStage() end

local function buildings(test)
    local found = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        if test(b) then found[#found + 1] = b end
    end
    return found
end

-- ---- locations: temple, tavern, hospital, library, guildhall ------------------------------

local plain = {temple = df.abstract_building_templest, tavern = df.abstract_building_inn_tavernst,
    hospital = df.abstract_building_hospitalst, library = df.abstract_building_libraryst,
    guildhall = df.abstract_building_guildhallst}

local function standing_location(name)
    for _, b in ipairs(dfhack.world.getCurrentSite().buildings) do
        if plain[name]:is_instance(b) then return true end
    end
    return false
end

local function free_room()
    for i, room in ipairs(state.rooms) do
        if not dfhack.buildings.findAtTile(room.x, room.y, room.z) and spot(room, room.size) then return i, room end
    end
end

local function open_location(name, number, extra)
    local room, x, y, z, width = state.rooms[tonumber(number)]
    if room then x, y, z, width = room.x, room.y, room.z, room.size
    else x, y, z = spot(nil, 3); width = 3 end
    if not x then return reply(false, 'no place for it') end
    local ok = pcall(quickfort.apply_blueprint, {mode = 'zone', pos = xyz2pos(x, y, z),
        data = ('m{location=%s%s}(%dx%d)'):format(name, extra or '', width, width)})
    ok = ok and standing_location(name)
    reply(ok, ok and ('set up a ' .. name) or 'could not set it up there')
end

function actions.location(name, number) open_location(name, number) end
function actions.guildhall(profession, number) open_location('guildhall', number, ' profession=' .. profession) end

local function offer_locations()
    local number = free_room() or 0
    local where_ = number == 0 and 'outdoors' or 'in room ' .. number
    for _, name in ipairs({'temple', 'tavern', 'hospital', 'library'}) do
        if not standing_location(name) then
            offer({'areas', 'locations'}, ('%s, %s'):format(name, where_), 'location', name, number)
        end
    end
    if not standing_location('guildhall') then
        local seen = {}
        for _, u in ipairs(dfhack.units.getCitizens()) do
            local p = df.profession[u.profession]
            -- children, babies and officials have no craft to build a hall for
            if p and p ~= 'STANDARD' and p ~= 'CHILD' and p ~= 'BABY' and p ~= 'ADMINISTRATOR' and not seen[p] then
                seen[p] = true
                offer({'areas', 'locations'}, ('guildhall for the %s, %s'):format(
                      dfhack.units.getProfessionName(u, true):lower(), where_), 'guildhall', p, number)
            end
        end
    end
end

-- ---- forbid, claim and dump ---------------------------------------------------------------

local function lying()  -- items on the ground that the fort knows of
    local found = {}
    for _, i in ipairs(df.global.world.items.other.IN_PLAY) do
        local f = i.flags
        if f.on_ground and not (f.trader or f.removed or f.garbage_collect or f.hostile) then
            local d = dfhack.maps.getTileFlags(i.pos.x, i.pos.y, i.pos.z)
            if d and not d.hidden then found[#found + 1] = i end
        end
    end
    return found
end

local sorts = {
    forbidden = {'claim everything forbidden', function(i) return i.flags.forbid end,
                 function(i) i.flags.forbid = false end},
    rotten = {'dump everything rotten', function(i) return i.flags.rotten and not i.flags.dump end,
              function(i) i.flags.dump, i.flags.forbid = true, false end},
}

function actions.things(what)
    local sort, n = sorts[what], 0
    if not sort then return reply(false, 'unknown order') end
    for _, i in ipairs(lying()) do
        if sort[2](i) then sort[3](i); n = n + 1 end
    end
    reply(n > 0, n > 0 and ('%s: %d things'):format(sort[1], n) or 'nothing like that')
end

local function offer_things()
    local items = lying()
    for _, what in ipairs({'forbidden', 'rotten'}) do
        for _, i in ipairs(items) do
            if sorts[what][2](i) then offer({'areas', 'items'}, sorts[what][1], 'things', what) break end
        end
    end
end

-- ---- kitchen --------------------------------------------------------------------------------

local cooking = {booze = 'drinks', brew = 'plants that can be brewed', fruit = 'fruit', seeds = 'seeds',
                 mill = 'plants that can be milled', tallow = 'tallow'}

function actions.kitchen(what, order)
    if not cooking[what] or (order ~= 'ban' and order ~= 'allow') then return reply(false, 'unknown order') end
    state.banned = state.banned or {}
    if (order == 'ban') == (state.banned[what] == true) then return reply(false, 'that is already so') end
    if order == 'ban' then dfhack.run_command_silent('ban-cooking', what)
    else dfhack.run_command_silent('ban-cooking', '--unban', what) end
    state.banned[what] = order == 'ban' or nil
    save()
    reply(true, (order == 'ban' and 'no longer cooking ' or 'cooking is allowed again: ') .. cooking[what])
end

local function offer_kitchen()
    for _, what in ipairs({'booze', 'brew', 'fruit', 'seeds', 'mill', 'tallow'}) do
        if (state.banned or {})[what] then
            offer({'make', 'kitchen rules'}, 'allow cooking ' .. cooking[what], 'kitchen', what, 'allow')
        else
            offer({'make', 'kitchen rules'}, 'do not cook ' .. cooking[what], 'kitchen', what, 'ban')
        end
    end
end

-- ---- crops ------------------------------------------------------------------------------------

local function plots()
    return buildings(function(b) return b:getType() == df.building_type.FarmPlot end)
end

local function plantable(plot)  -- crops with seeds in stock that can grow there this season
    local seeds, found = {}, {}
    for _, i in ipairs(df.global.world.items.other.SEEDS) do
        if env.usable(i) then seeds[i.mat_index] = (seeds[i.mat_index] or 0) + i:getStackSize() end
    end
    local d = dfhack.maps.getTileFlags(plot.x1, plot.y1, plot.z)
    local season = ({'SPRING', 'SUMMER', 'AUTUMN', 'WINTER'})[df.global.cur_season + 1]
    for i, plant in ipairs(df.global.world.raws.plants.all) do
        if seeds[i] and plant.flags[season] and env.underground(plant) == d.subterranean then
            found[#found + 1] = {index = i, id = plant.id, name = dfhack.df2utf(plant.name_plural), seeds = seeds[i]}
        end
    end
    return found
end

function actions.crop(place, id)
    for _, plot in ipairs(plots()) do
        local below = dfhack.maps.getTileFlags(plot.x1, plot.y1, plot.z).subterranean
        if below == (place == 'underground') then
            for _, c in ipairs(plantable(plot)) do
                if c.id == id then
                    state.crops = state.crops or {}
                    state.crops[place] = id
                    save()
                    plot.plant_id[df.global.cur_season] = c.index
                    return reply(true, ('the %s plot will grow %s'):format(place, c.name))
                end
            end
        end
    end
    reply(false, 'that cannot be planted now')
end

local function offer_crops()
    local done = {}
    for _, plot in ipairs(plots()) do
        local place = dfhack.maps.getTileFlags(plot.x1, plot.y1, plot.z).subterranean and 'underground' or 'outdoors'
        if not done[place] then
            done[place] = true
            local list = plantable(plot)
            if #list > 1 then
                for _, c in ipairs(list) do
                    offer({'fields and woods', 'crops'}, ('plant %s in the %s plot'):format(c.name, place),
                          'crop', place, c.id)
                    options[#options].seeds = c.seeds
                end
            end
        end
    end
end

-- ---- levers ---------------------------------------------------------------------------------

local function levers()
    return buildings(function(b)
        return b:getType() == df.building_type.Trap and b.trap_type == df.trap_type.Lever and complete(b)
    end)
end

local targets = {Door = 'door', Floodgate = 'floodgate', Bridge = 'bridge', Hatch = 'hatch'}

local function linkable()
    return buildings(function(b) return targets[df.building_type[b:getType()]] and complete(b) end)
end

local function free_mechanisms()
    local found = {}
    for _, i in ipairs(df.global.world.items.other.TRAPPARTS) do
        if env.usable(i) and not i.flags.in_job then found[#found + 1] = i end
    end
    return found
end

local function lever_job(lever, kind)
    local job = df.job:new()
    job.job_type = kind
    job.pos = xyz2pos(lever.centerx, lever.centery, lever.z)
    job.general_refs:insert('#', {new = df.general_ref_building_holderst, building_id = lever.id})
    lever.jobs:insert('#', job)
    dfhack.job.linkIntoWorld(job, true)
    return job
end

function actions.pull(number)
    local lever = levers()[tonumber(number)]
    if not lever then return reply(false, 'no such lever') end
    if #lever.jobs > 0 then return reply(false, 'that lever already has work waiting') end
    lever_job(lever, df.job_type.PullLever)
    reply(true, 'someone is to pull lever ' .. number)
end

function actions.link(number, id)
    local lever, target = levers()[tonumber(number)], df.building.find(tonumber(id))
    local parts = free_mechanisms()
    if not lever or not target then return reply(false, 'no such lever or building') end
    if #parts < 2 then return reply(false, 'needs 2 mechanisms') end
    local job = lever_job(lever, df.job_type.LinkBuildingToTrigger)
    job.general_refs:insert('#', {new = df.general_ref_building_triggertargetst, building_id = target.id})
    dfhack.job.attachJobItem(job, parts[1], df.job_role_type.LinkToTarget, -1, -1)
    dfhack.job.attachJobItem(job, parts[2], df.job_role_type.LinkToTrigger, -1, -1)
    dfhack.job.checkBuildingsNow()
    reply(true, 'the lever is to be connected')
end

local function offer_levers()
    local lack = #free_mechanisms() < 2 and '2 mechanisms' or nil
    for n, lever in ipairs(levers()) do
        offer({'dwarves', 'levers'}, 'pull lever ' .. n, 'pull', n)
        for _, b in ipairs(linkable()) do
            offer({'dwarves', 'levers'}, ('connect lever %d to the %s %d%s'):format(
                  n, targets[df.building_type[b:getType()]], b.id, lack and ' (needs ' .. lack .. ')' or ''),
                  'link', n, b.id)
            options[#options].needs = lack
        end
    end
end

-- ---- burrows ----------------------------------------------------------------------------------

local function burrow()
    for _, b in ipairs(df.global.plotinfo.burrows.list) do
        if b.name == 'Overseer' then return b end
    end
end

local function confined()
    local b = burrow()
    return b and #b.units > 0
end

function actions.burrow(number)
    local room = state.rooms[tonumber(number)]
    if not room then return reply(false, 'no such room') end
    if confined() then return reply(false, 'they are already confined') end
    local ok = pcall(quickfort.apply_blueprint, {mode = 'burrow', pos = xyz2pos(room.x, room.y, room.z),
        data = ('a{name=Overseer create=true}(%dx%d)'):format(room.size, room.size)})
    local b = ok and burrow()
    if not b then return reply(false, 'could not mark a burrow') end
    for _, u in ipairs(dfhack.units.getCitizens()) do dfhack.burrows.setAssignedUnit(b, u, true) end
    reply(true, 'everyone is confined to room ' .. number)
end

function actions.release()
    if not confined() then return reply(false, 'nobody is confined') end
    dfhack.burrows.clearUnits(burrow())
    reply(true, 'they may go anywhere again')
end

local function offer_burrow()
    if confined() then
        offer({'dwarves', 'burrow'}, 'let them out of the burrow', 'release')
    else
        for i, room in ipairs(state.rooms) do
            local a = env.tile(room.x, room.y, room.z)
            if a and a.shape == df.tiletype_shape.FLOOR then
                offer({'dwarves', 'burrow'}, 'confine everyone to room ' .. i, 'burrow', i)
                break
            end
        end
    end
end

return function()
    offer_locations()
    offer_things()
    offer_kitchen()
    offer_crops()
    offer_levers()
    offer_burrow()
end
