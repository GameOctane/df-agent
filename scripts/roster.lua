-- Runs inside the game. Prints the living dwarves as one line of JSON, for the viewers' panel.
local json = require('json')
local function text(s) return dfhack.df2utf(s) end
local function words(code) return (code:gsub('(%l)(%u)', '%1 %2'):lower()) end

local found = {}
for _, u in ipairs(dfhack.units.getCitizens()) do
    local job = u.job.current_job
    local titles = {}
    for _, p in ipairs(dfhack.units.getNoblePositions(u) or {}) do
        titles[#titles + 1] = text(p.position.name[0]):lower()
    end
    local needs = {}
    if u.counters2.thirst_timer >= 25000 then needs[#needs + 1] = 'thirsty' end
    if u.counters2.hunger_timer >= 50000 then needs[#needs + 1] = 'hungry' end
    local name = text(dfhack.translation.translateName(dfhack.units.getVisibleName(u)))
    found[#found + 1] = {
        name = name,
        job = text(dfhack.units.getProfessionName(u)),
        doing = job and words(df.job_type[job.job_type]) or 'idle',
        title = table.concat(titles, ', '),
        needs = table.concat(needs, ', '),
    }
end
print(json.encode({dwarves = found}, {pretty = false}))
