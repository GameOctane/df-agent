-- Runs inside the game. The ONLY things the agent is allowed to change.
-- Prints one line of JSON: {ok=..., message=..., ...}
local json = require('json')
local args = {...}
local verb = args[1]

local function reply(ok, message, extra)
    local t = extra or {}
    t.ok, t.message = ok, message
    print(json.encode(t, {pretty = false}))
end

local function gates()
    local found = {}
    for _, lever in ipairs(df.global.world.buildings.other.TRAP) do
        if lever.trap_type == df.trap_type.Lever then
            for _, m in ipairs(lever.linked_mechanisms) do
                local ref = dfhack.items.getGeneralRef(m, df.general_ref_type.BUILDING_HOLDER)
                local b = ref and ref:getBuilding()
                if b and b:getType() == df.building_type.Bridge then
                    local pending = false
                    for _, job in ipairs(lever.jobs) do
                        if job.job_type == df.job_type.PullLever then pending = true end
                    end
                    local f = b.gate_flags
                    found[#found + 1] = {
                        name = dfhack.df2utf(lever.name), lever = lever,
                        state = f.raising and 'raising' or f.lowering and 'lowering'
                                or f.raised and 'raised' or 'lowered',
                        pull_pending = pending,
                    }
                end
            end
        end
    end
    return found
end

local actions = {}

function actions.ready()
    reply(dfhack.isMapLoaded() and #dfhack.units.getCitizens() > 0, 'loaded')
end
-- Lift the speed cap so test runs finish sooner.
function actions.fast() df.global.enabler.fps = 1000; df.global.enabler.gfps = 10; reply(true, 'uncapped') end
function actions.screen()
    reply(true, ('focus=%s popups=%d paused=%s'):format(table.concat(dfhack.gui.getCurFocus(true), ','),
          #df.global.world.status.popups, tostring(df.global.pause_state)))
end
-- Announcement boxes freeze the game until someone presses Okay. Read and close them.
function actions.popups()
    local texts, popups = {}, df.global.world.status.popups
    while #popups > 0 do
        texts[#texts + 1] = dfhack.df2utf(popups[0].text):gsub('%[[^%]]*%]', '')
        popups[0]:delete()
        popups:erase(0)
    end
    reply(true, #texts .. ' popups closed', {texts = texts})
end
function actions.pause() df.global.pause_state = true; reply(true, 'paused') end
function actions.unpause() df.global.pause_state = false; reply(true, 'unpaused') end

-- Add a one-off manager order. Refuses to stack up duplicates.
local function order(spec, matches, amount, label)
    amount = math.tointeger(tonumber(amount))
    if not amount or amount < 1 or amount > 30 then return reply(false, 'amount must be 1-30') end
    for _, o in ipairs(df.global.world.manager_orders.all) do
        if matches(o) and #o.item_conditions == 0 and o.amount_left > 0 then
            return reply(false, label .. ' already queued, ' .. o.amount_left .. ' left')
        end
    end
    spec.amount_total = amount
    dfhack.run_command_silent('workorder', json.encode(spec, {pretty = false}))
    for _, o in ipairs(df.global.world.manager_orders.all) do
        if matches(o) and #o.item_conditions == 0 then
            -- A new fort's manager can leave orders unapproved, so approve our own.
            if #dfhack.units.getUnitsByNobleRole('MANAGER') > 0 then o.status.validated = true end
            return reply(true, ('queued %s x%d'):format(label, amount))
        end
    end
    reply(false, 'the game did not accept the order')
end

-- Jobs go straight onto a workshop: in a new fort, manager orders never start.
local function add_jobs(shop, label, wanted, n)
    n = math.tointeger(tonumber(n))
    if not n or n < 1 or n > 10 then return reply(false, 'amount must be 1-10') end
    local building
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.Workshop and b.type == shop
                and b:getBuildStage() == b:getMaxBuildStage() then building = b end
    end
    if not building then return reply(false, 'no finished workshop for ' .. label) end
    if #building.jobs > 0 then return reply(false, 'that workshop is busy with ' .. #building.jobs .. ' jobs') end
    local recipe
    for _, j in ipairs(require('dfhack.workshops').getJobs(df.building_type.Workshop, shop, -1)) do
        if wanted(j.job_fields) then recipe = j break end
    end
    if not recipe then return reply(false, 'no recipe for ' .. label) end
    for _ = 1, n do
        local job = df.job:new()
        for field, value in pairs(recipe.job_fields) do job[field] = value end
        job.pos = xyz2pos(building.centerx, building.centery, building.z)
        job.general_refs:insert('#', {new = df.general_ref_building_holderst, building_id = building.id})
        for _, item in ipairs(recipe.items) do
            local want = df.job_item:new()
            want:assign(item)
            job.job_items.elements:insert('#', want)
        end
        building.jobs:insert('#', job)
        dfhack.job.linkIntoWorld(job, true)
    end
    dfhack.job.checkBuildingsNow()
    reply(true, label .. ' x' .. n .. ' added')
end

function actions.brew(n)
    add_jobs(df.workshop_type.Still, 'brewing',
             function(f) return f.reaction_name == 'BREW_DRINK_FROM_PLANT' end, n)
end

function actions.barrel(n)
    add_jobs(df.workshop_type.Carpenters, 'barrels',
             function(f) return f.job_type == df.job_type.MakeBarrel end, n)
end

function actions.cook(n)
    order({job = 'PrepareMeal', meal_ingredients = 2},
          function(o) return o.job_type == df.job_type.PrepareMeal end, n, 'cooking')
end

function actions.gates()
    local list = gates()
    for _, g in ipairs(list) do g.lever = nil end
    reply(true, #list .. ' gates', {gates = list})
end

-- Say what you want ('raised' = closed); it pulls the lever only if needed.
-- A dwarf has to walk to the lever, so this takes game time.
function actions.gate(name, want)
    if want ~= 'raised' and want ~= 'lowered' then return reply(false, 'want raised or lowered') end
    for _, g in ipairs(gates()) do
        if g.name:lower() == tostring(name):lower() then
            if g.pull_pending then return reply(false, 'a pull is already on the way') end
            if g.state == 'raising' or g.state == 'lowering' then return reply(false, 'gate is moving') end
            if g.state == want then return reply(true, g.name .. ' is already ' .. want) end
            reqscript('lever').leverPullJob(g.lever, true)
            return reply(true, 'sent a dwarf to pull: ' .. g.name)
        end
    end
    reply(false, 'no gate called ' .. tostring(name))
end

-- Apply a blueprint from the repo's blueprints/ folder at a map position.
function actions.blueprint(name, x, y, z, dry)
    if not tostring(name):match('^[%w_-]+$') then return reply(false, 'bad blueprint name') end
    if not (tonumber(x) and tonumber(y) and tonumber(z)) then return reply(false, 'need x y z') end
    local cmd = {'quickfort', 'run', 'agent/' .. name .. '.csv', '-c', ('%d,%d,%d'):format(x, y, z)}
    if dry == 'dry' then cmd[#cmd + 1] = '--dry-run' end
    local output, status = dfhack.run_command_silent(table.unpack(cmd))
    reply(status == CR_OK, dfhack.df2utf(output))
end

-- Give the manager job to a citizen; without a manager, work orders never start.
function actions.manager()
    if #dfhack.units.getUnitsByNobleRole('MANAGER') > 0 then return reply(true, 'already have a manager') end
    local fort = df.historical_entity.find(df.global.plotinfo.group_id)
    for _, pos in ipairs(fort.positions.own) do
        if pos.responsibilities.MANAGE_PRODUCTION then
            for _, a in ipairs(fort.positions.assignments) do
                if a.position_id == pos.id and a.histfig == -1 then
                    local unit = dfhack.units.getCitizens()[1]
                    local hf = df.historical_figure.find(unit.hist_figure_id)
                    hf.entity_links:insert('#', {new = df.histfig_entity_link_positionst,
                        entity_id = fort.id, link_strength = 100,
                        assignment_id = a.id, start_year = df.global.cur_year})
                    a.histfig = hf.id
                    a.histfig2 = hf.id
                    -- The game looks the manager up in this index; without it orders never start.
                    fort.assignments_by_type.MANAGE_PRODUCTION:insert('#', a)
                    return reply(true, 'appointed ' .. dfhack.df2utf(dfhack.units.getReadableName(unit)))
                end
            end
        end
    end
    reply(false, 'no vacant manager post')
end

-- Put one workshop on open ground near the wagon (or first citizen).
local workshops = {still = df.workshop_type.Still, carpenter = df.workshop_type.Carpenters}
function actions.workshop(kind)
    if not workshops[kind] then return reply(false, 'unknown workshop ' .. tostring(kind)) end
    local function exists()
        for _, b in ipairs(df.global.world.buildings.all) do
            if b:getType() == df.building_type.Workshop and b.type == workshops[kind] then return true end
        end
        return false
    end
    if exists() then return reply(true, kind .. ' already placed') end
    local from = dfhack.units.getCitizens()[1].pos
    for r = 3, 30 do
        for dy = -r, r do
            for dx = -r, r do
                local x, y = from.x + dx, from.y + dy  -- top-left corner of the 3x3
                if math.max(math.abs(dx), math.abs(dy)) == r
                        and dfhack.buildings.checkFreeTiles(xyz2pos(x, y, from.z), {x = 3, y = 3})
                        and dfhack.maps.canWalkBetween(from, xyz2pos(x + 1, y + 1, from.z)) then
                    dfhack.run_command_silent('quickfort', 'run', 'agent/' .. kind .. '.csv',
                        '-c', ('%d,%d,%d'):format(x, y, from.z))
                    if exists() then return reply(true, 'placed ' .. kind) end
                end
            end
        end
    end
    reply(false, 'no open ground for ' .. kind)
end

-- Mark wild shrubs for gathering and let DFHack keep a small log supply.
function actions.gather()
    local output, status = dfhack.run_command_silent('getplants', '-s', '-a')
    reply(status == CR_OK, 'gathering: ' .. dfhack.df2utf(output):gsub('%s+', ' '):sub(1, 120))
end

function actions.autochop()
    dfhack.run_command_silent('enable', 'autochop')
    dfhack.run_command_silent('autochop', 'target', '20', '10')
    reply(true, 'autochop on')
end

-- An underground farm, in stages. Call it repeatedly: dig, then plot, then planting.
local KEY = 'df-agent/farm'

local function tile(x, y, z)
    local tt = dfhack.maps.getTileType(x, y, z)
    if not tt then return end
    local flags = dfhack.maps.getTileFlags(x, y, z)
    return df.tiletype.attrs[tt], flags
end

-- Dry, underground soil. (Looks one step into unrevealed ground, which a player could not.)
local function soil(x, y, z)
    local a, f = tile(x, y, z)
    return a and a.shape == df.tiletype_shape.WALL and a.material == df.tiletype_material.SOIL
        and f.subterranean and f.flow_size == 0 and not f.water_table
end

local function find_farm_site()
    local from = dfhack.units.getCitizens()[1].pos
    local maxx, maxy = dfhack.maps.getTileSize()
    local best, best_distance
    for z = from.z, from.z - 3, -1 do
        for y = 3, maxy - 4 do
            for x = 3, maxx - 4 do
                local a = tile(x, y, z)
                -- any walkable spot: hillside openings are often ramps, not floor
                if a and a.shape ~= df.tiletype_shape.WALL then
                    local distance = math.abs(x - from.x) + math.abs(y - from.y) + 10 * math.abs(z - from.z)
                    if (not best or distance < best_distance) and dfhack.maps.canWalkBetween(from, xyz2pos(x, y, z)) then
                        for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                            -- one corridor tile, then a 4x4 room
                            local dig = {{x + d[1], y + d[2]}}
                            local x1 = d[1] == 1 and x + 2 or d[1] == -1 and x - 5 or x - 1
                            local y1 = d[2] == 1 and y + 2 or d[2] == -1 and y - 5 or y - 1
                            for ry = y1, y1 + 3 do
                                for rx = x1, x1 + 3 do dig[#dig + 1] = {rx, ry} end
                            end
                            local ok = true
                            for _, t in ipairs(dig) do ok = ok and soil(t[1], t[2], z) end
                            if ok then
                                best, best_distance = {x = x1, y = y1, z = z, dig = dig}, distance
                                break
                            end
                        end
                    end
                end
            end
        end
    end
    return best
end

function actions.farm()
    local site = dfhack.persistent.getSiteData(KEY)
    if not site then
        site = find_farm_site()
        if not site then return reply(false, 'no soil to farm near the camp') end
        for _, t in ipairs(site.dig) do
            dfhack.maps.getTileFlags(t[1], t[2], site.z).dig = df.tile_dig_designation.Default
            dfhack.maps.getTileBlock(t[1], t[2], site.z).flags.designated = true
        end
        dfhack.persistent.saveSiteData(KEY, site)
        return reply(true, ('digging a farm room at %d,%d,%d'):format(site.x, site.y, site.z))
    end
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.FarmPlot then
            -- Plump helmets all year: edible, brewable, and the embark brings seed.
            for i, plant in ipairs(df.global.world.raws.plants.all) do
                if plant.id == 'MUSHROOM_HELMET_PLUMP' then
                    for season = 0, 3 do b.plant_id[season] = i end
                end
            end
            local built = b:getBuildStage() == b:getMaxBuildStage()
            return reply(true, built and 'farm ready' or 'farm plot being built')
        end
    end
    local dug = 0
    for y = site.y, site.y + 3 do
        for x = site.x, site.x + 3 do
            if tile(x, y, site.z).shape == df.tiletype_shape.FLOOR then dug = dug + 1 end
        end
    end
    if dug < 16 then return reply(true, ('digging, %d of 16'):format(dug)) end
    dfhack.run_command_silent('quickfort', 'run', 'agent/farm.csv', '-c', ('%d,%d,%d'):format(site.x, site.y, site.z))
    reply(true, 'placing the farm plot')
end

-- Curve balls that viewers can send. See docs/curveballs.md for what was observed.
function actions.curve(name, viewer)
    local run = dfhack.run_command_silent
    if name == 'revive' then
        -- brings back the viewer's own named dwarf or animal
        for _, u in ipairs(df.global.world.units.all) do
            if viewer and u.name.nickname == viewer and not dfhack.units.isAlive(u) then
                dfhack.run_command_silent('full-heal', '-r', '--unit', tostring(u.id))
                if dfhack.units.isAlive(u) then return reply(true, dfhack.df2utf(dfhack.units.getReadableName(u))) end
                return reply(false, 'could not be raised')
            end
        end
        return reply(false, 'nothing of yours has died')
    end
    if name == 'adopt' or name == 'namedwarf' then
        -- only a Twitch login can become a name, never free text
        if not viewer or #viewer > 25 or not viewer:match('^[%w_]+$') then return reply(false, 'bad name') end
        local free = {}
        for _, u in ipairs(df.global.world.units.active) do
            local wanted = name == 'namedwarf' and dfhack.units.isCitizen(u)
                or name == 'adopt' and dfhack.units.isTame(u) and not dfhack.units.isCitizen(u)
                   and dfhack.units.isFortControlled(u)
            if wanted and dfhack.units.isAlive(u) and u.name.nickname == '' then
                -- ducks first
                table.insert(free, dfhack.units.getRaceName(u) == 'BIRD_DUCK' and 1 or #free + 1, u)
            end
        end
        if #free == 0 then return reply(false, 'nobody left to name') end
        dfhack.units.setNickname(free[1], viewer)
        return reply(true, dfhack.df2utf(dfhack.units.getReadableName(free[1])))
    end
    if name == 'rain' then
        run('weather', 'rain')
    elseif name == 'snow' then
        run('weather', 'snow')
    elseif name == 'speed' then
        run('superdwarf', 'all')
        -- lasts 25200 game ticks: about four minutes at normal speed
        dfhack.timeout(25200, 'ticks', function() dfhack.run_command_silent('superdwarf', 'clear') end)
    elseif name == 'legends' then
        run('armoks-blessing', 'all')
    elseif name == 'babies' then
        run('catsplosion', 'DWARF')
    elseif name == 'cats' then
        run('catsplosion')
    elseif name == 'rot' then
        run('deteriorate', 'now', 'food')
    elseif name == 'caravan' then
        run('force', 'Caravan')
    elseif name == 'migrants' then
        if #dfhack.units.getCitizens() <= 7 then return reply(false, 'no migrants until a first wave has come') end
        run('migrants-now')
    elseif name == 'mood' then
        for _, u in ipairs(dfhack.units.getCitizens()) do
            if u.mood >= 0 then return reply(false, 'someone is already in a mood') end
        end
        for _, u in ipairs(dfhack.units.getCitizens()) do
            if not u.job.current_job then
                run('strangemood', '--force', '--id', tostring(u.id))
                if u.mood >= 0 then return reply(true, 'a mood has struck') end
            end
        end
        return reply(false, 'no dwarf could be struck')
    else
        return reply(false, 'unknown curve ball')
    end
    reply(true, name .. ' sent')
end

if actions[verb] then actions[verb](table.unpack(args, 2))
else reply(false, 'unknown action ' .. tostring(verb)) end
