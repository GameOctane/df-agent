-- How much designated work is left, as JSON.
local json = require('json')
local dig = 0
for _, block in ipairs(df.global.world.map.map_blocks) do
    for x = 0, 15 do
        for y = 0, 15 do
            if block.designation[x][y].dig ~= df.tile_dig_designation.No then dig = dig + 1 end
        end
    end
end
local unbuilt, built = 0, 0
for _, b in ipairs(df.global.world.buildings.all) do
    local kind = b:getType()
    if kind ~= df.building_type.Stockpile and kind ~= df.building_type.Civzone then
        if b:getBuildStage() < b:getMaxBuildStage() then unbuilt = unbuilt + 1 else built = built + 1 end
    end
end
print(json.encode({dig = dig, unbuilt = unbuilt, built = built}, {pretty = false}))
