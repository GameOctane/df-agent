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
            return reply(true, ('queued %s x%d'):format(label, amount))
        end
    end
    reply(false, 'the game did not accept the order')
end

function actions.brew(n)
    order({job = 'CustomReaction', reaction = 'BREW_DRINK_FROM_PLANT'},
          function(o) return o.reaction_name == 'BREW_DRINK_FROM_PLANT' end, n, 'brewing')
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

if actions[verb] then actions[verb](table.unpack(args, 2))
else reply(false, 'unknown action ' .. tostring(verb)) end
