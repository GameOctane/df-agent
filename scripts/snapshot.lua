-- Runs inside the game. Prints one line of JSON describing the fort.
-- Argument: id of the last announcement already logged (-1 on the first call).
local json = require('json')
local since = tonumber(({...})[1]) or -1
local function name(u) return dfhack.df2utf(dfhack.units.getReadableName(u)) end

local citizens, idle = dfhack.units.getCitizens(), 0
for _, u in ipairs(citizens) do
    if not u.job.current_job then idle = idle + 1 end
end

-- What each is doing, in the game's own words, as its list of creatures shows a player.
local doing = {}
for _, u in ipairs(citizens) do
    local job = u.job.current_job
    local what = job and (dfhack.df2utf(dfhack.job.getName(job)):gsub('[Uu]nknown material ', '')) or 'No job'
    doing[what] = (doing[what] or 0) + 1
end

-- Count usable items of one kind (a stack of 5 drinks counts as 5).
local function count(kind)
    local n = 0
    local plant = kind == 'PLANT' or kind == 'PLANT_GROWTH'  -- most leaves and grains cannot be eaten
    for _, item in ipairs(df.global.world.items.other[kind]) do
        local f = item.flags
        if not (f.rotten or f.trader or f.forbid or f.dump or f.garbage_collect
                or f.removed or f.hostile)
           and (not plant or dfhack.matinfo.decode(item).material.flags.EDIBLE_RAW) then
            n = n + item:getStackSize()
        end
    end
    return n
end

local empty_barrels = 0
for _, b in ipairs(df.global.world.items.other.BARREL) do
    if #dfhack.items.getContainedItems(b) == 0 and not b.flags.trader and not b.flags.in_job then
        empty_barrels = empty_barrels + 1
    end
end

-- Only what a player could see: no peeking at hidden creatures.
local threats, danger = {}, {}
for _, u in ipairs(df.global.world.units.active) do
    if dfhack.units.isAlive(u) and dfhack.units.isDanger(u)
            and not dfhack.units.isHidden(u) and not u.flags1.caged
            and not dfhack.units.isCitizen(u) then
        threats[#threats + 1] = name(u)
        danger[#danger + 1] = {id = u.id, name = name(u)}
    end
end

-- The cause is recorded on the death "incident", not reliably on the unit.
local function cause(u)
    local incident = u.counters.death_id >= 0 and df.incident.find(u.counters.death_id)
    local id = incident and incident.death_cause or u.counters.death_cause
    return df.death_type[id] or 'unknown'
end

local dead = {}
for _, u in ipairs(df.global.world.units.all) do
    if dfhack.units.isDead(u) and dfhack.units.isOwnGroup(u) then
        dead[#dead + 1] = {id = u.id, name = name(u),
                           cause = cause(u), order = u.counters.death_id}
    end
end
-- oldest death first: incidents are numbered as they happen
table.sort(dead, function(a, b)
    if a.order ~= b.order then return a.order < b.order end
    return a.id < b.id
end)

-- alerts: the announcements the game's own settings box, pause the game for or light the alert button for
-- (data/init/announcements.txt)
local events, alerts, last = {}, {}, since
local reports = df.global.world.status.reports
for _, r in ipairs(reports) do
    if since >= 0 and r.id > since then
        local text = (dfhack.df2utf(r.text):gsub('%[[BRP]%]', ''))
        events[#events + 1] = {year = r.year, tick = r.time, text = text}
        local f = r.type >= 0 and df.global.d_init.announcements.flags[r.type]
        if f and (f.DO_MEGA or f.PAUSE or f.ALERT) then
            alerts[#alerts + 1] = {type = df.announcement_type[r.type], text = text}
        end
    end
    last = math.max(last, r.id)
end

print(json.encode({
    year = df.global.cur_year, tick = df.global.cur_year_tick,
    paused = df.global.pause_state,
    unhappy = (function() local n = 0 for _, u in ipairs(citizens) do if dfhack.units.getStressCategory(u) <= 1 then n = n + 1 end end return n end)(),
    -- how many dwarves have had each thought that asks for something to be built
    complaints = (function()
        local wanted = {SleptGrass = 'beds', SleptDirt = 'beds', SleptMud = 'beds', SleptFloor = 'beds',
                        SleptRocks = 'beds', LackChairs = 'chairs', LackTables = 'tables', LackWell = 'a well'}
        local who = {}
        for _, u in ipairs(citizens) do
            local mine = {}
            for _, e in ipairs(u.status.current_soul.personality.emotions) do
                local want = wanted[df.unit_thought_type[e.thought]]
                if want then mine[want] = true end
            end
            for want in pairs(mine) do who[want] = (who[want] or 0) + 1 end
        end
        return who
    end)(),
    population = #citizens, jobs = doing, idle = idle, empty_barrels = empty_barrels,
    drink = count('DRINK'), meals = count('FOOD'),
    raw_food = count('MEAT') + count('FISH') + count('PLANT') + count('CHEESE')
               + count('PLANT_GROWTH'),
    threats = threats, danger = danger, dead = dead,
    events = events, alerts = alerts, last_report = last,
}, {pretty = false}))
