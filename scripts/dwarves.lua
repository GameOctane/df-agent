-- Who does what: jobs (work details), positions and the military. Loaded by overseer.lua.
local env = ...
local offer, actions, reply = env.offer, env.actions, env.reply
local origin = env.origin

local function slug(text)
    return (dfhack.df2utf(text):lower():gsub('[^%w]+', '_'):gsub('^_', ''):gsub('_$', ''))
end

local function adults()
    local found = {}
    for _, u in ipairs(dfhack.units.getCitizens()) do
        if dfhack.units.isAdult(u) then found[#found + 1] = u end
    end
    -- whoever has nothing to do comes first
    table.sort(found, function(a, b)
        if (a.job.current_job == nil) ~= (b.job.current_job == nil) then return a.job.current_job == nil end
        return a.id < b.id
    end)
    return found
end

-- ---- jobs ------------------------------------------------------------------------------

local function details()
    local found = {}
    for _, w in ipairs(df.global.plotinfo.labor_info.work_details) do
        found[#found + 1] = {name = slug(w.name), label = dfhack.df2utf(w.name):lower(), detail = w}
    end
    return found
end

local function has(vector, id)
    for i, v in ipairs(vector) do if v == id then return i end end
end

local function apply(w)  -- give or take the labours, as the game does when the screen is used
    local mode = df.work_detail_mode[w.flags.mode]
    for _, u in ipairs(adults()) do
        local can = mode == 'EverybodyDoesThis' or mode == 'OnlySelectedDoesThis' and has(w.assigned_units, u.id) ~= nil
        for labor, allowed in ipairs(w.allowed_labors) do
            if allowed then u.status.labors[labor] = can end
        end
        u.uniform.pickup_flags.update = true  -- as the labour screen does, so a new miner fetches a pick
    end
    local update = df.global.plotinfo.equipment.update
    update.weapon = true
end

local modes = {everybody = 'EverybodyDoesThis', only_chosen = 'OnlySelectedDoesThis', nobody = 'NobodyDoesThis'}

function actions.job(name, what)
    for _, d in ipairs(details()) do
        if d.name == name then
            local w = d.detail
            if modes[what] then
                if df.work_detail_mode[w.flags.mode] == modes[what] then return reply(false, 'that is already so') end
                w.flags.mode = df.work_detail_mode[modes[what]]
            elseif (what == 'add' or what == 'remove') and df.work_detail_mode[w.flags.mode] == modes.nobody then
                return reply(false, 'the job is set to nobody')
            elseif what == 'remove' and df.work_detail_mode[w.flags.mode] == modes.everybody then
                return reply(false, 'the job is set to everybody')
            elseif what == 'add' then
                if df.work_detail_mode[w.flags.mode] == modes.everybody then
                    return reply(false, 'everybody already does that')
                end
                local chosen
                for _, u in ipairs(adults()) do
                    if not has(w.assigned_units, u.id) then chosen = u break end
                end
                if not chosen then return reply(false, 'everyone already does that') end
                w.assigned_units:insert('#', chosen.id)
                apply(w)
                return reply(true, dfhack.df2utf(dfhack.units.getReadableName(chosen)) .. ' joins the ' .. d.label)
            elseif what == 'remove' then
                local last
                for i = #w.assigned_units - 1, 0, -1 do
                    local u = df.unit.find(w.assigned_units[i])
                    if u and dfhack.units.isAlive(u) then last = i break end
                end
                if not last then return reply(false, 'nobody to take off') end
                w.assigned_units:erase(last)
            else
                return reply(false, 'unknown order')
            end
            apply(w)
            return reply(true, d.label .. ': ' .. what:gsub('_', ' '))
        end
    end
    reply(false, 'no such job')
end

-- ---- positions -------------------------------------------------------------------------

local function fortress() return df.historical_entity.find(df.global.plotinfo.group_id) end

local function assignments()  -- [code] = {assignment, index}
    local entity, codes, found = fortress(), {}, {}
    for _, p in ipairs(entity.positions.own) do codes[p.id] = p.code end
    for index, a in ipairs(entity.positions.assignments) do
        local code = codes[a.position_id]
        if code and not found[code] then found[code] = {assignment = a, index = index} end
    end
    return found
end

local appointable = {'manager', 'bookkeeper', 'broker', 'chief_medical_dwarf', 'sheriff', 'militia_commander'}

local function squad_of(found)
    local a = found and found.assignment
    return a and a.squad_id >= 0 and df.squad.find(a.squad_id) or nil
end

local function appoint(code)
    local found = assignments()[code:upper()]
    if not found or found.assignment.histfig >= 0 then return nil end
    local ready = adults()  -- those with no position first; one dwarf may hold several
    table.sort(ready, function(a, b)
        local x, y = #(dfhack.units.getNoblePositions(a) or {}), #(dfhack.units.getNoblePositions(b) or {})
        if x ~= y then return x < y end
        return a.id < b.id
    end)
    for _, u in ipairs(ready) do
        do
            local hf = df.historical_figure.find(u.hist_figure_id)
            if hf then
                found.assignment.histfig = hf.id
                found.assignment.histfig2 = hf.id
                hf.entity_links:insert('#', {new = df.histfig_entity_link_positionst, entity_id = fortress().id,
                    link_strength = 100, assignment_id = found.assignment.id, assignment_vector_idx = found.index,
                    start_year = df.global.cur_year})
                return u
            end
        end
    end
end

function actions.appoint(code)
    local u = appoint(code)
    if not u then return reply(false, 'nobody could be appointed') end
    reply(true, ('%s is now %s'):format(dfhack.df2utf(dfhack.units.getReadableName(u)), code:gsub('_', ' ')))
end

-- ---- military --------------------------------------------------------------------------

local function squad()
    return squad_of(assignments().MILITIA_COMMANDER)
end

local function members(s)
    local n = 0
    for _, p in ipairs(s.positions) do if p.occupant >= 0 then n = n + 1 end end
    return n
end

local function civilians()
    local found = {}
    for _, u in ipairs(adults()) do
        if u.military.squad_id < 0 then found[#found + 1] = u end
    end
    return found
end

local function dangers()
    local found = {}
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isAlive(u) and dfhack.units.isDanger(u) and not dfhack.units.isHidden(u)
                and not dfhack.units.isCitizen(u) and not u.flags1.caged then
            found[#found + 1] = u
        end
    end
    return found
end

local function clear_orders(s)
    while #s.orders > 0 do
        local order = s.orders[0]
        s.orders:erase(0)
        order:delete()
    end
end

local categories = {'body', 'head', 'pants', 'gloves', 'shoes', 'shield', 'weapon'}

local function uniforms()  -- the game's own uniform templates
    local found = {}
    for _, u in ipairs(fortress().uniforms) do
        local label = dfhack.df2utf(u.name)
        found[#found + 1] = {name = slug(label), label = label:lower(), template = u}
    end
    return found
end

local function routines()  -- the game's own schedules: off duty, training and so on
    local found = {}
    for i, r in ipairs(df.global.plotinfo.alerts.routines) do
        local label = dfhack.df2utf(r.name)
        found[#found + 1] = {name = slug(label), label = label:lower(), index = i}
    end
    return found
end

local function barracks()
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.Civzone and b.type == df.civzone_type.Barracks then return b end
    end
end

local function re_equip(s)  -- tell the game to hand out gear again
    for k, _ in pairs(df.global.plotinfo.equipment.update) do df.global.plotinfo.equipment.update[k] = true end
    for _, p in ipairs(s.positions) do
        local hf = p.occupant >= 0 and df.historical_figure.find(p.occupant)
        local u = hf and df.unit.find(hf.unit_id)
        if u then u.uniform.pickup_flags.update = true end
    end
end

function actions.uniform(name)
    local s = squad()
    if not s then return reply(false, 'there is no squad') end
    for _, found in ipairs(uniforms()) do
        if found.name == name then
            local t = found.template
            for _, position in ipairs(s.positions) do
                for _, cat in ipairs(categories) do
                    local list = position.equipment.uniform[cat]
                    while #list > 0 do
                        local old = list[0]
                        list:erase(0)
                        old:delete()
                    end
                    for i, item_type in ipairs(t.uniform_item_types[cat]) do
                        local spec = df.squad_uniform_spec:new()
                        local info = t.uniform_item_info[cat][i]
                        spec.item = -1
                        spec.item_type = item_type
                        spec.item_subtype = t.uniform_item_subtypes[cat][i]
                        spec.material_class = info.material_class
                        spec.mattype = info.mattype
                        spec.matindex = info.matindex
                        spec.color = info.item_color
                        for k, v in pairs(info.indiv_choice) do spec.indiv_choice[k] = v end
                        list:insert('#', spec)
                    end
                end
            end
            re_equip(s)
            return reply(true, 'the squad is to wear: ' .. found.label)
        end
    end
    reply(false, 'no such uniform')
end

function actions.routine(name)
    local s = squad()
    if not s then return reply(false, 'there is no squad') end
    for _, found in ipairs(routines()) do
        if found.name == name then
            s.cur_routine_idx = found.index
            return reply(true, 'squad schedule: ' .. found.label)
        end
    end
    reply(false, 'no such schedule')
end

function actions.barracks()
    local s, zone = squad(), barracks()
    if not s or not zone then return reply(false, 'needs a squad and a barracks zone') end
    local ok = dfhack.military.updateRoomAssignments(s.id, zone.id, {train = true})
    reply(ok ~= false, ok ~= false and 'the squad is to train at the barracks' or 'could not assign it')
end

local function wild()  -- creatures in sight that are not the fort's: [race] = units
    local found = {}
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isAlive(u) and not dfhack.units.isHidden(u) and not dfhack.units.isCitizen(u)
                and not dfhack.units.isFortControlled(u) and not u.flags1.merchant and not u.flags1.diplomat
                and dfhack.units.isAnimal(u) then
            local race = slug(dfhack.units.getRaceReadableNameById(u.race))
            found[race] = found[race] or {}
            table.insert(found[race], u)
        end
    end
    return found
end

function actions.prey(race)
    local s, targets_ = squad(), wild()[race]
    if not s then return reply(false, 'there is no squad') end
    if not targets_ then return reply(false, 'none in sight') end
    clear_orders(s)
    local order = df.squad_order_kill_listst:new()
    for _, u in ipairs(targets_) do order.units:insert('#', u.id) end
    order.year, order.year_tick = df.global.cur_year, df.global.cur_year_tick
    s.orders:insert('#', order)
    reply(true, 'the squad is to hunt the ' .. race:gsub('_', ' '))
end

function actions.squad(what)
    if what == 'form' then
        local found = assignments().MILITIA_COMMANDER
        if not found then return reply(false, 'no militia commander position') end
        if found.assignment.histfig < 0 and not appoint('militia_commander') then return reply(false, 'nobody to lead it') end
        local s = squad() or dfhack.military.makeSquad(found.assignment.id)
        if not s then return reply(false, 'could not form a squad') end
        return reply(true, 'formed a squad')
    end
    local s = squad()
    if not s then return reply(false, 'there is no squad') end
    if what == 'recruit' then
        local u = civilians()[1]
        if not u then return reply(false, 'nobody left to recruit') end
        local ok = false
        for i = 1, #s.positions - 1 do  -- the first empty place in the squad
            if s.positions[i].occupant < 0 then ok = dfhack.military.addToSquad(u.id, s.id, i) break end
        end
        return reply(ok, ok and (dfhack.df2utf(dfhack.units.getReadableName(u)) .. ' joins the squad') or 'no room')
    elseif what == 'dismiss' then
        for i = #s.positions - 1, 0, -1 do
            local hf = s.positions[i].occupant >= 0 and df.historical_figure.find(s.positions[i].occupant)
            if hf and hf.unit_id >= 0 then
                dfhack.military.removeFromSquad(hf.unit_id)
                return reply(true, 'dismissed a soldier')
            end
        end
        return reply(false, 'nobody to dismiss')
    elseif what == 'attack' then
        local targets = dangers()
        if #targets == 0 then return reply(false, 'no enemy in sight') end
        clear_orders(s)
        local order = df.squad_order_kill_listst:new()
        for _, u in ipairs(targets) do order.units:insert('#', u.id) end
        order.year, order.year_tick = df.global.cur_year, df.global.cur_year_tick
        s.orders:insert('#', order)
        return reply(true, ('ordered to attack %d'):format(#targets))
    elseif what == 'gather' then
        clear_orders(s)
        local order = df.squad_order_movest:new()
        order.pos.x, order.pos.y, order.pos.z = origin.x, origin.y, origin.z
        order.year, order.year_tick = df.global.cur_year, df.global.cur_year_tick
        s.orders:insert('#', order)
        return reply(true, 'ordered to the starting place')
    elseif what == 'stand_down' then
        clear_orders(s)
        return reply(true, 'orders cancelled')
    end
    reply(false, 'unknown order')
end

return function()
    for _, d in ipairs(details()) do
        local menu = {'dwarves', 'jobs', d.label}
        local mode = df.work_detail_mode[d.detail.flags.mode]
        local function offer(m, text, verb, job, what)  -- as on the labour screen, what is set shows as set
            local so = modes[what] == mode or what == 'add' and mode == modes.everybody
            local why = so and 'already so' or (what == 'add' or what == 'remove') and mode == modes.nobody and 'nobody does this'
                or what == 'remove' and mode == modes.everybody and 'everybody does this'
            env.offer(m, why and text .. ' (' .. why .. ')' or text, verb, job, what)
            if why then env.options[#env.options].needs = why end
        end
        offer(menu, ('%s: one more dwarf'):format(d.label), 'job', d.name, 'add')
        if #d.detail.assigned_units > 0 then offer(menu, ('%s: one dwarf fewer'):format(d.label), 'job', d.name, 'remove') end
        offer(menu, ('%s: everybody does this'):format(d.label), 'job', d.name, 'everybody')
        offer(menu, ('%s: only chosen dwarves'):format(d.label), 'job', d.name, 'only_chosen')
        offer(menu, ('%s: nobody does this'):format(d.label), 'job', d.name, 'nobody')
    end
    local found = assignments()
    for _, code in ipairs(appointable) do
        local f = found[code:upper()]
        if f and f.assignment.histfig < 0 then
            offer({'dwarves', 'positions'}, 'appoint a ' .. code:gsub('_', ' '), 'appoint', code)
        end
    end
    local s = squad()
    if not s then
        if found.MILITIA_COMMANDER then offer({'military'}, 'form a squad', 'squad', 'form') end
        return
    end
    if #civilians() > 0 and members(s) < #s.positions then offer({'military'}, 'recruit a dwarf into the squad', 'squad', 'recruit') end
    if members(s) > 0 then offer({'military'}, 'dismiss a soldier', 'squad', 'dismiss') end
    if #dangers() > 0 then offer({'military'}, 'order the squad to attack the enemies in sight', 'squad', 'attack') end
    if members(s) == 0 then return end  -- orders go to soldiers
    offer({'military'}, 'order the squad to the starting place', 'squad', 'gather')
    local races = {}
    for race in pairs(wild()) do races[#races + 1] = race end
    table.sort(races)
    for _, race in ipairs(races) do
        offer({'military', 'attack a creature'}, 'the squad hunts the ' .. race:gsub('_', ' '), 'prey', race)
    end
    for _, u in ipairs(uniforms()) do
        offer({'military', 'uniform'}, 'squad wears: ' .. u.label, 'uniform', u.name)
    end
    for _, r in ipairs(routines()) do
        if r.index ~= s.cur_routine_idx then
            offer({'military', 'schedule'}, 'squad schedule: ' .. r.label, 'routine', r.name)
        end
    end
    if barracks() and #s.rooms == 0 then offer({'military'}, 'train the squad at the barracks', 'barracks') end
    if #s.orders > 0 then offer({'military'}, "cancel the squad's orders", 'squad', 'stand_down') end
end
