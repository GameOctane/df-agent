-- How many usable items of each type the fort has. For the stuck detector (watch.py): never shown to the model.
local json = require('json')
local counts = {}
for _, kind in ipairs{'TRAPPARTS', 'BLOCKS', 'BUCKET', 'CHAIN', 'BARREL', 'BIN', 'BED', 'CHAIR', 'TABLE', 'DOOR'} do
    local n = 0
    for _, item in ipairs(df.global.world.items.other[kind]) do
        local f = item.flags
        if not (f.trader or f.forbid or f.dump or f.garbage_collect or f.removed or f.hostile
                or f.in_building or f.construction) then
            n = n + item:getStackSize()
        end
    end
    counts[kind] = n
end
print(json.encode(counts))
