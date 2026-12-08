-- Point the view at the busiest group of dwarves. Moves only the camera, never the game.
local citizens = dfhack.units.getCitizens()
if #citizens == 0 then return end
local function near(a, b) return a.pos.z == b.pos.z and math.abs(a.pos.x - b.pos.x) <= 12 and math.abs(a.pos.y - b.pos.y) <= 7 end
local best, group = nil, {}
for _, a in ipairs(citizens) do
    local g = {}
    for _, b in ipairs(citizens) do if near(a, b) then g[#g + 1] = b end end
    if #g > #group then best, group = a, g end
end
local x, y = 0, 0
for _, u in ipairs(group) do x, y = x + u.pos.x, y + u.pos.y end
local target = xyz2pos(x // #group, y // #group, best.pos.z)
-- stay put unless the action has really moved, so the picture is not jumpy
local last = _G.df_agent_camera
if not last or last.z ~= target.z or math.abs(last.x - target.x) > 6 or math.abs(last.y - target.y) > 4 then
    _G.df_agent_camera = {x = target.x, y = target.y, z = target.z}
    dfhack.gui.revealInDwarfmodeMap(target, true, false)
end
print(('%d of %d dwarves in view'):format(#group, #citizens))
