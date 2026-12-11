-- The Twitch names viewers have given this fort's dwarves, living or dead. For viewers.py: never shown to the model.
local json = require('json')
local fort = df.global.plotinfo
local names = {}
for _, u in ipairs(df.global.world.units.all) do
    local nick = u.name.nickname
    if u.race == fort.race_id and u.civ_id == fort.civ_id and not (u.flags1.merchant or u.flags1.diplomat)
            and nick ~= '' and #nick <= 25 and nick:match('^[%w_]+$') then
        names[#names + 1] = nick
    end
end
print(json.encode({names = names}))
