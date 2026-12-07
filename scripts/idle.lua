-- Count dwarves who have no job right now.
local citizens = dfhack.units.getCitizens()
local idle = 0
for _, u in ipairs(citizens) do
    if not u.job.current_job then
        idle = idle + 1
    end
end
print(('%d of %d dwarves are idle'):format(idle, #citizens))
