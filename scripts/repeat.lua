-- The repeat button on a workshop's queued task. Loaded by overseer.lua.
-- The game's words for it: "Click to set this task to repeat indefinitely."
local env = ...
local offer, actions, reply = env.offer, env.actions, env.reply
local kinds, kind_list, standing = env.kinds, env.kind_list, env.standing

local function task_name(job) return dfhack.df2utf(dfhack.job.getName(job)):lower() end
local function slug(text) return (text:gsub('[^%w]+', '_')) end

local function queued()  -- the tasks listed in finished workshops
    local have, found = standing(), {}
    for _, key in ipairs(kind_list) do
        for _, b in ipairs(have[key] or {}) do
            if b:getBuildStage() == b:getMaxBuildStage() then
                for _, job in ipairs(b.jobs) do
                    if job.job_type ~= df.job_type.ConstructBuilding and job.job_type ~= df.job_type.DestroyBuilding then
                        found[#found + 1] = {key = key, name = task_name(job), job = job}
                    end
                end
            end
        end
    end
    return found
end

local function set(key, name, value, done)
    for _, t in ipairs(queued()) do
        if t.key == key and slug(t.name) == name and t.job.flags['repeat'] ~= value then
            t.job.flags['repeat'] = value
            return reply(true, done .. t.name)
        end
    end
    reply(false, 'no such task in the workshop now')
end

function actions.repeat_task(key, name) set(key, name, true, 'set to repeat indefinitely: ') end
function actions.end_repeat(key, name) set(key, name, false, 'no longer repeating: ') end

return function()
    local listed = {}
    for _, t in ipairs(queued()) do
        local on = t.job.flags['repeat']
        local verb = on and 'end_repeat' or 'repeat_task'
        local id = verb .. t.key .. slug(t.name)
        if not listed[id] then
            listed[id] = true
            offer({'make', 'at the ' .. kinds[t.key].label},
                  (on and 'stop repeating: ' or 'repeat indefinitely: ') .. t.name, verb, t.key, slug(t.name))
        end
    end
end
