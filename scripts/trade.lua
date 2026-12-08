-- Trading. Loaded by overseer.lua.
-- The depot, the hauling and the caravan are the game's own. THE HAGGLING IS OURS (and the broker
-- only has to be appointed, not walk over): the
-- trade screen cannot be driven from here, so "buy" swaps goods lying at the depot for merchant goods
-- worth two thirds as much. Nothing appears from nowhere, but merchants are never offended.
local env = ...
local offer, actions, reply = env.offer, env.actions, env.reply

local function depot()
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.TradeDepot then return b, b:getBuildStage() == b:getMaxBuildStage() end
    end
end

local sells = {
    finished_goods = {'FIGURINE', 'AMULET', 'SCEPTER', 'CROWN', 'RING', 'EARRING', 'BRACELET', 'TOY', 'INSTRUMENT',
                      'GOBLET', 'FLASK', 'TOTEM'},
    furniture = {'BED', 'CHAIR', 'TABLE', 'DOOR', 'CABINET', 'BOX', 'STATUE', 'COFFIN'},
    wood = {'WOOD'}, stone = {'BOULDER', 'BLOCKS'}, cloth_and_leather = {'CLOTH', 'SKIN_TANNED', 'THREAD'},
    clothing = {'ARMOR', 'SHOES', 'HELM', 'GLOVES', 'PANTS'}, weapons = {'WEAPON', 'TRAPCOMP', 'AMMO'},
    gems = {'SMALLGEM', 'GEM', 'ROUGH'},
}
local buys = {
    food = {'MEAT', 'FISH', 'PLANT', 'CHEESE', 'EGG', 'PLANT_GROWTH', 'FOOD'}, drink = {'DRINK'}, seeds = {'SEEDS'},
    wood = {'WOOD'}, cloth_and_leather = {'CLOTH', 'SKIN_TANNED', 'THREAD'}, metal_bars = {'BAR'},
    tools_and_weapons = {'WEAPON', 'TOOL', 'ARMOR', 'SHIELD', 'AMMO', 'ANVIL'},
}
local sell_order = {'finished_goods', 'furniture', 'wood', 'stone', 'cloth_and_leather', 'clothing', 'weapons', 'gems'}
local buy_order = {'food', 'drink', 'seeds', 'wood', 'cloth_and_leather', 'metal_bars', 'tools_and_weapons'}

local function is(item, kinds)
    local name = df.item_type[item:getType()]
    for _, k in ipairs(kinds) do if k == name then return true end end
    for _, inside in ipairs(dfhack.items.getContainedItems(item)) do  -- a barrel of fish is fish
        if is(inside, kinds) then return true end
    end
    return false
end

local function value(item)
    local total = dfhack.items.getValue(item)
    for _, inside in ipairs(dfhack.items.getContainedItems(item)) do total = total + value(inside) end
    return total
end

-- what lies at the depot: ours or the merchants'
local function at_depot(b, merchants)
    local found = {}
    for _, held in ipairs(b.contained_items) do
        local item = held.item
        if held.use_mode == 0 and item.flags.trader == merchants then found[#found + 1] = item end
    end
    return found
end

local function spare(kinds, limit)  -- our own loose goods
    local found = {}
    for _, item in ipairs(df.global.world.items.other.IN_PLAY) do
        local f = item.flags
        if not (f.trader or f.forbid or f.dump or f.rotten or f.in_building or f.construction or f.in_job
                or f.removed or f.garbage_collect or f.hostile or f.foreign and f.in_inventory)
                and is(item, kinds) and not f.in_inventory and dfhack.items.canTrade(item) then
            found[#found + 1] = item
            if #found >= limit then break end
        end
    end
    return found
end

local function caravan()
    for _, u in ipairs(df.global.world.units.active) do
        if u.flags1.merchant and dfhack.units.isAlive(u) then return true end
    end
    return false
end

function actions.haul(name)
    local b, built = depot()
    if not built then return reply(false, 'no finished trade depot') end
    if not caravan() then return reply(false, 'no merchants are here') end
    local n = 0
    for _, item in ipairs(spare(sells[name] or {}, 10)) do
        if dfhack.items.markForTrade(item, b) then n = n + 1 end
    end
    reply(n > 0, n > 0 and ('%d %s to be carried to the depot'):format(n, name:gsub('_', ' ')) or 'nothing to carry')
end

local function broker()
    for _, u in ipairs(dfhack.units.getCitizens()) do
        for _, p in ipairs(dfhack.units.getNoblePositions(u) or {}) do
            if p.position.code == 'BROKER' then return u end
        end
    end
end

local function broker()
    for _, u in ipairs(dfhack.units.getCitizens()) do
        for _, p in ipairs(dfhack.units.getNoblePositions(u) or {}) do
            if p.position.code == 'BROKER' then return u end
        end
    end
end

function actions.buy(name)
    local b, built = depot()
    if not built then return reply(false, 'no finished trade depot') end
    if not broker() then return reply(false, 'there is no broker to do the trading') end
    local wanted, ours, funds = {}, at_depot(b, false), 0
    for _, item in ipairs(at_depot(b, true)) do
        if is(item, buys[name] or {}) then wanted[#wanted + 1] = item end
    end
    if #wanted == 0 then return reply(false, 'the merchants have none') end
    for _, item in ipairs(ours) do funds = funds + value(item) end
    if funds == 0 then return reply(false, 'you have nothing at the depot to pay with') end
    table.sort(wanted, function(x, y) return value(x) < value(y) end)
    local budget, price, bought = funds * 2 // 3, 0, {}
    for _, item in ipairs(wanted) do
        if price + value(item) > budget then break end
        price, bought[#bought + 1] = price + value(item), item
    end
    if #bought == 0 then return reply(false, ('not enough: %d at the depot, the cheapest costs %d'):format(funds, value(wanted[1]))) end
    local function owner(item, merchants)
        item.flags.trader = merchants
        for _, inside in ipairs(dfhack.items.getContainedItems(item)) do owner(inside, merchants) end
    end
    local paid, owed = 0, price * 3 // 2
    for _, item in ipairs(ours) do
        if paid >= owed then break end
        paid = paid + value(item)
        owner(item, true)
    end
    for _, item in ipairs(bought) do
        owner(item, false)
        dfhack.items.moveToGround(item, xyz2pos(b.centerx, b.centery, b.z))
    end
    reply(true, ('traded goods worth %d for %d %s worth %d'):format(paid, #bought, name:gsub('_', ' '), price))
end

return function()
    local b, built = depot()
    if not built then return end
    for _, name in ipairs(sell_order) do
        if caravan() and #spare(sells[name], 1) > 0 then
            offer({'trade', 'carry goods to the depot'}, 'carry ' .. name:gsub('_', ' ') .. ' to the depot', 'haul', name)
        end
    end
    if broker() and #at_depot(b, true) > 0 and #at_depot(b, false) > 0 then
        for _, name in ipairs(buy_order) do
            offer({'trade', 'buy from the merchants'}, 'buy ' .. name:gsub('_', ' '), 'buy', name)
        end
    end
end
