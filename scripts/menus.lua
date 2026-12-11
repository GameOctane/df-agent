-- The task lists of the workshops and furnaces, as the game's own "Add new task" menu shows them (read off
-- it in DF 53.17), with the job each entry makes. DFHack's list (dfhack.workshops) has only some of them:
-- no weapons or armor at all. Loaded by overseer.lua.
local env = ...
local workshops = require('dfhack.workshops')

-- its smelting list prints as it goes, which would spoil the JSON we print
workshops.print, workshops.printall = function() end, function() end

local jt, it, vec = df.job_type, df.item_type, df.job_item_vector_id
local raws = df.global.world.raws

local function civ() return df.historical_entity.find(df.global.plotinfo.civ_id) end

-- one material or part a job asks for
local function item(spec)
    local want = {item_type = -1, mat_type = -1, mat_index = -1, quantity = 1, vector_id = vec.IN_PLAY}
    for k, v in pairs(spec) do want[k] = v end
    if spec.item_type then want.item_type = it[spec.item_type] end
    if spec.vector then want.vector_id, want.vector = vec[spec.vector], nil end
    return want
end

local FUEL = {item_type = 'BAR', mat_type = df.builtin_mats.COAL, vector = 'BAR'}
local function stock(kind, extra)  -- 'WOOD' -> a log, from the logs
    local spec = {item_type = kind, vector = kind}
    for k, v in pairs(extra or {}) do spec[k] = v end
    return item(spec)
end
local ROCK = function(flags) return stock('BOULDER', {mat_type = 0, flags2 = flags, flags3 = {hard = true}}) end
local function remains(part, n)  -- bone, shell, horn...
    return item{flags1 = {unrotten = true}, flags2 = {body_part = true, [part] = true}, vector = 'ANY_REFUSE', quantity = n or 1}
end
local function cloth(fibre)
    return stock('CLOTH', {flags2 = {[fibre] = true}, quantity = 10000, min_dimension = 10000})
end

-- the metals there are bars of; the game lists every metal, but an order needs its bars. With none, iron.
local function metals()
    local found, list = {}, {}
    for _, kind in ipairs{'BAR', 'CLOTH'} do  -- adamantine is woven before it is worked
        for _, bar in ipairs(df.global.world.items.other[kind]) do
            local m = env.usable(bar) and dfhack.matinfo.decode(bar)
            if m and m.mode == 'inorganic' and m.material.flags.IS_METAL then found[m.index] = true end
        end
    end
    if not next(found) then
        for i, m in ipairs(raws.inorganics.all) do if m.id == 'IRON' then found[i] = true end end
    end
    for index in pairs(found) do list[#list + 1] = index end
    table.sort(list)
    return list
end

-- The kinds of item this civilisation makes: (its definition, its subtype) for each in one of its lists.
local function permitted(list, defs)
    local found = {}
    for _, subtype in ipairs(civ().resources[list]) do
        found[#found + 1] = {def = raws.itemdefs[defs][subtype], sub = subtype}
    end
    return found
end

local function tools(wanted)  -- the civilisation's own, among these
    local found = {}
    for _, t in ipairs(permitted('tool_type', 'tools')) do
        local id = t.def.id:gsub('^ITEM_TOOL_', '')
        if wanted:find(' ' .. id .. ' ', 1, true) then found[#found + 1] = t end
    end
    return found
end
local SMALL = ' NEST_BOX JUG LARGE_POT HIVE SCROLL_ROLLERS BOOK_BINDING DIE '
local LARGE = ' BOOKCASE PEDESTAL ALTAR '
local HAUL = ' MINECART WHEELBARROW STEPLADDER '

local function named(def)
    local adjective = def.adjective
    return (adjective ~= '' and adjective .. ' ' or '') .. def.name
end

-- Clothing and armor: which of the civilisation's pieces can be made of a material with this flag on them.
local garments = {
    {'armor_type', 'armor', 'MakeArmor'}, {'pants_type', 'pants', 'MakePants'},
    {'helm_type', 'helms', 'MakeHelm'}, {'gloves_type', 'gloves', 'MakeGloves', true},
    {'shoes_type', 'shoes', 'MakeShoes', true}, {'shield_type', 'shields', 'MakeShield'},
}
local function worn(flag, each)
    for _, g in ipairs(garments) do
        for _, p in ipairs(permitted(g[1], g[2])) do
            local fits
            if g[2] == 'shields' then fits = flag == 'LEATHER' or flag == 'METAL' or flag == 'WOOD'
            else fits = p.def.props.flags[flag] end
            if fits then
                local what = g[4] and p.def.name_plural or p.def.name
                each(g[3], p.sub, what, g[4], p.def, g[2])
            end
        end
    end
end

-- what a list is filled into: entry(words, job, items, {submenus}, extra job fields)
local function builder(list)
    return function(words, job, items, menu, fields, category, whole)
        local f = {job_type = jt[job], mat_type = -1, mat_index = -1, item_subtype = -1}
        for k, v in pairs(fields or {}) do f[k] = v end
        list[#list + 1] = {said = words, menu = menu or {}, job = {job_fields = f, items = items, category = category, whole = whole}}
    end
end

local trinkets = {{'crafts', 'MakeCrafts'}, {'amulet', 'MakeAmulet'}, {'bracelet', 'MakeBracelet'},
    {'earring', 'MakeEarring'}, {'crown', 'MakeCrown'}, {'figurine', 'MakeFigurine'}, {'ring', 'MakeRing'},
    {'gem', 'MakeGem'}, {'scepter', 'MakeScepter'}}
local function trinket(add, what, skip, items, menu, fields, category)
    for _, t in ipairs(trinkets) do
        if not skip[t[1]] then
            local words = t[1] == 'gem' and ('make large %s gem'):format(what) or ('make %s %s'):format(what, t[1])
            add(words, t[2], items(), menu, fields, category)
        end
    end
end

local function forge(add, magma)
    local function fuelled(...)
        local items = {...}
        if not magma then items[#items + 1] = item(FUEL) end
        return items
    end
    for _, index in ipairs(metals()) do
        local mat = raws.inorganics.all[index].material
        local metal, f = mat.state_name.Solid, mat.flags
        local function make(words, job, bars, category, sub, extra)
            local items = fuelled(item{item_type = 'BAR', mat_type = 0, mat_index = index, quantity = bars,
                                       min_dimension = 150, vector = 'BAR'})
            if extra then items = extra end
            add(words, job, items, {category, metal}, {mat_type = 0, mat_index = index, item_subtype = sub or -1})
        end
        local function size(def) return 150 * math.max(1, def.material_size // 3) end

        local weapons = permitted('weapon_type', 'weapons')
        for _, w in ipairs(permitted('digger_type', 'weapons')) do weapons[#weapons + 1] = w end
        for _, w in ipairs(weapons) do
            local right
            if w.def.skill_melee == df.job_skill.MINING then right = f.ITEMS_DIGGER
            elseif w.def.skill_ranged >= 0 then right = f.ITEMS_WEAPON_RANGED
            else right = f.ITEMS_WEAPON end
            if right then
                make(('forge %s %s'):format(metal, named(w.def)), 'MakeWeapon', size(w.def), 'weapons and ammunition', w.sub)
            end
        end
        if f.ITEMS_AMMO then
            for _, a in ipairs(permitted('ammo_type', 'ammo')) do
                make(('forge twenty-five %s %s'):format(metal, a.def.name_plural), 'MakeAmmo', 150,
                     'weapons and ammunition', a.sub)
            end
        end
        if f.ITEMS_ARMOR then
            worn('METAL', function(job, sub, what, pair, def)
                local words = pair and ('forge pair of %s %s'):format(metal, what) or ('forge %s %s'):format(metal, what)
                make(words, job, size(def), 'armor', sub)
            end)
        end
        if f.ITEMS_HARD then
            local function furniture(words, job, bars) make(words, job, bars, 'furniture') end
            furniture('forge ' .. metal .. ' cage', 'MakeCage', 450)
            furniture('forge ' .. metal .. ' chain', 'MakeChain', 150)
            furniture('forge ' .. metal .. ' animal trap', 'MakeAnimalTrap', 150)
            furniture('forge ' .. metal .. ' bucket', 'MakeBucket', 150)
            furniture('forge ' .. metal .. ' barrel', 'MakeBarrel', 450)
            furniture('make ' .. metal .. ' blocks', 'ConstructBlocks', 150)
            for _, p in ipairs{{'armor stand', 'ConstructArmorStand'}, {'door', 'ConstructDoor'},
                    {'floodgate', 'ConstructFloodgate'}, {'hatch cover', 'ConstructHatchCover'},
                    {'grate', 'ConstructGrate'}, {'statue', 'ConstructStatue'}, {'cabinet', 'ConstructCabinet'},
                    {'chest', 'ConstructChest'}, {'throne', 'ConstructThrone'}, {'sarcophagus', 'ConstructCoffin'},
                    {'table', 'ConstructTable'}, {'weapon rack', 'ConstructWeaponRack'}, {'bin', 'ConstructBin'},
                    {'splint', 'ConstructSplint'}, {'crutch', 'ConstructCrutch'}} do
                furniture(('make %s %s'):format(metal, p[1]), p[2], 450)
            end
            furniture('forge ' .. metal .. ' pipe section', 'MakePipeSection', 450)

            local function other(words, job, bars, sub) make(words, job, bars, 'other objects', sub) end
            other('make ' .. metal .. ' crafts', 'MakeCrafts', 150)
            other('forge three ' .. metal .. ' goblets', 'MakeGoblet', 150)
            other('forge ' .. metal .. ' toy', 'MakeToy', 150)
            for _, t in ipairs(tools(SMALL)) do other(('forge %s %s'):format(metal, t.def.name), 'MakeTool', 150, t.sub) end
            for _, t in ipairs(tools(HAUL .. LARGE)) do other(('forge %s %s'):format(metal, t.def.name), 'MakeTool', 300, t.sub) end
            other('forge three ' .. metal .. ' flasks', 'MakeFlask', 150)
            other('mint ' .. metal .. ' coins', 'MintCoins', 150)
            make('stud with ' .. metal, 'StudWith', 1, 'other objects', nil, {
                item{item_type = 'BAR', mat_type = 0, mat_index = index, vector = 'BAR'},
                item{flags1 = {improvable = true}}})
            for _, p in ipairs{{'amulet', 'MakeAmulet'}, {'bracelet', 'MakeBracelet'}, {'earring', 'MakeEarring'},
                    {'crown', 'MakeCrown'}, {'figurine', 'MakeFigurine'}, {'ring', 'MakeRing'},
                    {'scepter', 'MakeScepter'}} do
                other(('make %s %s'):format(metal, p[1]), p[2], 150)
            end
            other('make large ' .. metal .. ' gem', 'MakeGem', 150)
        end
        if f.ITEMS_ANVIL then make('forge ' .. metal .. ' anvil', 'ForgeAnvil', 450, 'other objects') end
        if f.ITEMS_AMMO then
            for _, a in ipairs(permitted('siegeammo_type', 'siege_ammo')) do
                make(('forge %s %s head'):format(metal, a.def.name), 'MakeBallistaArrowHead', 450, 'siege equipment', a.sub)
            end
        end
        if f.ITEMS_WEAPON then
            for _, t in ipairs(permitted('trapcomp_type', 'trapcomps')) do
                local words = ('forge %s%s %s'):format(t.def.adjective ~= '' and t.def.adjective .. ' ' or '', metal, t.def.name)
                -- the game's words: "forge giant iron axe blade", "forge large, serrated iron disc"
                make(words, 'MakeTrapComponent', size(t.def), 'trap components', t.sub)
            end
            make('make ' .. metal .. ' mechanisms', 'ConstructMechanisms', 150, 'trap components')
        end
        if f.ITEMS_SOFT then  -- adamantine: woven, then sewn at the forge
            local function strands(n)
                return fuelled(item{item_type = 'CLOTH', mat_type = 0, mat_index = index, quantity = n,
                                    min_dimension = 10000, vector = 'CLOTH'})
            end
            local function sew(words, job, sub, n)
                add(words, job, strands(n), {'metal clothing'}, {mat_type = 0, mat_index = index, item_subtype = sub or -1})
            end
            worn('SOFT', function(job, sub, what, pair, def)
                if def.props.flags.METAL or job == 'MakeShield' then return end
                sew(('forge %s%s %s'):format(pair and 'pair of ' or '', metal, what), job, sub, 10000 * def.material_size)
            end)
            sew('make ' .. metal .. ' backpack', 'MakeBackpack', nil, 20000)
            sew('make ' .. metal .. ' quiver', 'MakeQuiver', nil, 20000)
        end
    end
end

local function bowyer(add)
    for _, w in ipairs(permitted('weapon_type', 'weapons')) do
        if w.def.skill_ranged >= 0 then
            local at = {item_subtype = w.sub}
            add('make bone ' .. named(w.def), 'MakeWeapon', {remains('bone')}, nil, at, 'bone')
            add('make wooden ' .. named(w.def), 'MakeWeapon', {stock('WOOD')}, nil, at, 'wood')
        end
    end
end

local fibres = {{'cloth', 'plant', 'cloth'}, {'silk', 'silk', 'silk'}, {'yarn', 'yarn', 'yarn'}}

local function clothier(add)
    for _, m in ipairs(fibres) do
        local word, flag, category = m[1], m[2], m[3]
        local menu = {word}
        worn('SOFT', function(job, sub, what, pair)
            if job == 'MakeShield' then return end
            add(('make %s%s %s'):format(pair and 'pair of ' or '', word, what), job, {cloth(flag)}, menu,
                {item_subtype = sub}, category)
        end)
        add('make ' .. word .. ' bag', 'ConstructBag', {cloth(flag)}, menu, nil, category)
        add('make ' .. word .. ' rope', 'MakeChain', {cloth(flag)}, menu, nil, category)
        add('sew ' .. word .. ' image', 'SewImage',
            {item{flags1 = {empty = true}, flags2 = {sewn_imageless = true}}, cloth(flag)}, menu, nil, category)
    end
end

local function leatherworks(add)
    local function hide() return stock('SKIN_TANNED') end
    worn('LEATHER', function(job, sub, what, pair)
        add(('make %sleather %s'):format(pair and 'pair of ' or '', what), job, {hide()}, nil,
            {item_subtype = sub}, 'leather')
    end)
    add('make leather bag', 'ConstructBag', {hide()}, nil, nil, 'leather')
    add('make three leather waterskins', 'MakeFlask', {hide()}, nil, nil, 'leather')
    add('make leather backpack', 'MakeBackpack', {hide()}, nil, nil, 'leather')
    add('make leather quiver', 'MakeQuiver', {hide()}, nil, nil, 'leather')
    add('sew leather image', 'SewImage', {item{flags1 = {empty = true}, flags2 = {sewn_imageless = true}}, hide()}, nil,
        nil, 'leather')
end

local function craftsdwarf(add)
    local function rock() return {ROCK({non_economic = true})} end
    local stone = {mat_type = 0}
    add('make rock crafts', 'MakeCrafts', rock(), {'rock'}, stone)
    add('make three rock mugs', 'MakeGoblet', rock(), {'rock'}, stone)
    for _, w in ipairs(permitted('weapon_type', 'weapons')) do
        if w.def.id == 'ITEM_WEAPON_SWORD_SHORT' then  -- obsidian and a log
            add('make rock short sword', 'MakeWeapon', {
                stock('BOULDER', {mat_type = 0, flags1 = {sharpenable = true}, flags3 = {hard = true}}),
                stock('WOOD', {flags2 = {plant = true}})}, {'rock'}, {mat_type = 0, item_subtype = w.sub})
        end
    end
    for _, t in ipairs(tools(SMALL)) do
        add('make rock ' .. t.def.name, 'MakeTool', rock(), {'rock'}, {mat_type = 0, item_subtype = t.sub})
    end
    add('make rock toy', 'MakeToy', rock(), {'rock'}, stone)
    trinket(add, 'rock', {crafts = true}, rock, {'rock'}, stone)

    local function log() return {stock('WOOD')} end
    add('make wooden crafts', 'MakeCrafts', log(), {'wood'}, nil, 'wood')
    add('make three wooden cups', 'MakeGoblet', log(), {'wood'}, nil, 'wood')
    for _, a in ipairs(permitted('ammo_type', 'ammo')) do
        add('make twenty-five wooden ' .. a.def.name_plural, 'MakeAmmo', log(), {'wood'}, {item_subtype = a.sub}, 'wood')
        add('make five bone ' .. a.def.name_plural, 'MakeAmmo', {remains('bone')}, {'bone'}, {item_subtype = a.sub}, 'bone')
    end
    for _, t in ipairs(tools(SMALL)) do
        add('make wooden ' .. t.def.name, 'MakeTool', log(), {'wood'}, {item_subtype = t.sub}, 'wood')
    end
    trinket(add, 'wooden', {crafts = true}, log, {'wood'}, nil, 'wood')

    for _, m in ipairs{{'bone', 'bone', 'BARRED'}, {'shell', 'shell', 'SCALED'}} do
        local word, part, flag = m[1], m[2], m[3]
        local function parts() return {remains(part)} end
        add('decorate with ' .. word, 'DecorateWith', {remains(part), item{flags1 = {improvable = true}}}, {word}, nil, part)
        add('make ' .. word .. ' crafts', 'MakeCrafts', parts(), {word}, nil, part)
        worn(flag, function(job, sub, what, pair, def)
            if job == 'MakeShield' then return end
            local n = word == 'bone' and (def.material_size + 1) // 2 or 1
            add(('make %s%s %s'):format(pair and 'pair of ' or '', word, what), job, {remains(part, n)}, {word},
                {item_subtype = sub}, part)
        end)
        trinket(add, word, {crafts = true, scepter = word == 'shell'}, parts, {word}, nil, part)
    end

    for _, m in ipairs{{'ivory/tooth', 'ivory_tooth', 'tooth'}, {'horn', 'horn', 'horn'}, {'pearl', 'pearl', 'pearl'}} do
        local word, part, category = m[1], m[2], m[3]
        add('decorate with ' .. word, 'DecorateWith', {remains(part), item{flags1 = {improvable = true}}}, nil, nil, category)
        trinket(add, word, {scepter = word == 'pearl'}, function() return {remains(part)} end, nil, nil, category)
    end
    add('make totem', 'MakeTotem', {remains('totemable')})
    for index, m in ipairs(raws.inorganics.all) do
        if #m.thread_metal.mat_index > 0 then
            add('extract metal strands', 'ExtractMetalStrands',
                {stock('BOULDER', {mat_type = 0, mat_index = index})}, nil, {mat_type = 0, mat_index = index})
            break
        end
    end
    local woven = {cloth = true, silk = true, yarn = true}
    for _, m in ipairs(fibres) do
        trinket(add, m[1], {crown = true, figurine = true, ring = true, gem = true, scepter = true},
                function() return {cloth(m[2])} end, nil, nil, woven[m[1]] and m[3])
    end
    trinket(add, 'leather', {crown = true, figurine = true, ring = true, gem = true, scepter = true},
            function() return {stock('SKIN_TANNED')} end, nil, nil, 'leather')
end

local function carpenter(add)
    local function log() return {stock('WOOD')} end
    local function wooden(words, job, sub) add(words, job, log(), nil, {item_subtype = sub or -1}, 'wood') end
    for _, s in ipairs(permitted('shield_type', 'shields')) do wooden('make wooden ' .. s.def.name, 'MakeShield', s.sub) end
    for _, w in ipairs(permitted('training_weapon_type', 'weapons')) do
        wooden('make wooden ' .. named(w.def), 'MakeWeapon', w.sub)
    end
    wooden('make wooden barrel', 'MakeBarrel')
    wooden('make four wooden blocks', 'ConstructBlocks')
    wooden('make wooden bucket', 'MakeBucket')
    wooden('make wooden animal trap', 'MakeAnimalTrap')
    wooden('make wooden cage', 'MakeCage')
    wooden('make bed', 'ConstructBed')
    for _, p in ipairs{{'armor stand', 'ConstructArmorStand'}, {'chair', 'ConstructThrone'}, {'casket', 'ConstructCoffin'},
            {'door', 'ConstructDoor'}, {'floodgate', 'ConstructFloodgate'}, {'hatch cover', 'ConstructHatchCover'},
            {'grate', 'ConstructGrate'}, {'cabinet', 'ConstructCabinet'}, {'bin', 'ConstructBin'},
            {'chest', 'ConstructChest'}, {'weapon rack', 'ConstructWeaponRack'}, {'table', 'ConstructTable'},
            {'pipe section', 'MakePipeSection'}, {'splint', 'ConstructSplint'}, {'crutch', 'ConstructCrutch'}} do
        wooden('make wooden ' .. p[1], p[2])
    end
    for _, t in ipairs(permitted('trapcomp_type', 'trapcomps')) do
        if t.def.flags.WOOD then
            wooden(('make %s wooden %s'):format(t.def.adjective, t.def.name), 'MakeTrapComponent', t.sub)
        end
    end
    for _, t in ipairs(tools(HAUL .. LARGE)) do wooden('make wooden ' .. t.def.name, 'MakeTool', t.sub) end
end

local function mason(add)
    local function rock() return {ROCK({non_economic = true})} end
    local stone = {mat_type = 0}
    for _, p in ipairs{{'armor stand', 'ConstructArmorStand'}, {'blocks', 'ConstructBlocks'}, {'throne', 'ConstructThrone'},
            {'coffin', 'ConstructCoffin'}, {'door', 'ConstructDoor'}, {'floodgate', 'ConstructFloodgate'},
            {'hatch cover', 'ConstructHatchCover'}, {'grate', 'ConstructGrate'}, {'cabinet', 'ConstructCabinet'},
            {'coffer', 'ConstructChest'}, {'statue', 'ConstructStatue'}, {'slab', 'ConstructSlab'},
            {'table', 'ConstructTable'}, {'weapon rack', 'ConstructWeaponRack'}, {'quern', 'ConstructQuern'},
            {'millstone', 'ConstructMillstone'}} do
        add('make rock ' .. p[1], p[2], rock(), nil, stone)
    end
    for _, t in ipairs(tools(LARGE)) do
        add('make rock ' .. t.def.name, 'MakeTool', rock(), nil, {mat_type = 0, item_subtype = t.sub})
    end
end

local function jeweler(add)
    add('cut gems', 'CutGems', {stock('ROUGH', {flags3 = {gem = true}})})
    add('cut raw glass into gems', 'CutGlass', {stock('ROUGH', {flags1 = {glass = true}})})
    add('polish stones', 'PolishStones', {stock('BOULDER', {flags3 = {stone = true}})})
    local gems = {{'cut gems', 'EncrustWithGems', 'flags3', 'gem'}, {'cut glass', 'EncrustWithGlass', 'flags1', 'glass'},
                  {'polished stones', 'EncrustWithStones', 'flags3', 'stone'}}
    local targets = {{'furniture', {furniture = true, improvable = true, not_bin = true}, 4},
                     {'finished goods', {finished_goods = true, improvable = true}, 1024},
                     {'ammo', {ammo = true, improvable = true}, 64}}
    for _, t in ipairs(targets) do
        for _, g in ipairs(gems) do
            add(('encrust %s with %s'):format(t[1], g[1]), g[2],
                {stock('SMALLGEM', {[g[3]] = {[g[4]] = true}}), item{flags1 = t[2]}}, nil, nil, nil, t[3])
        end
    end
end

local function siege(add)
    local function log() return {stock('WOOD')} end
    for _, p in ipairs{{'ballista parts', 'ConstructBallistaParts'}, {'catapult parts', 'ConstructCatapultParts'},
            {'bolt thrower parts', 'ConstructBoltThrowerParts'}} do
        add('make ' .. p[1], p[2], log(), nil, nil, 'wood')
    end
    for _, a in ipairs(permitted('siegeammo_type', 'siege_ammo')) do
        for _, index in ipairs(metals()) do
            local mat = raws.inorganics.all[index].material
            if mat.flags.ITEMS_AMMO then
                add(('assemble %s %s'):format(mat.state_name.Solid, a.def.name), 'AssembleSiegeAmmo',
                    {stock('WOOD'), stock('BALLISTAARROWHEAD', {mat_type = 0, mat_index = index})}, nil,
                    {mat_type = 0, mat_index = index, item_subtype = a.sub})
            end
        end
        add('assemble wooden ' .. a.def.name, 'AssembleSiegeAmmo', log(), nil, {item_subtype = a.sub}, 'wood')
    end
end

local function mechanic(add)
    add('make rock mechanisms', 'ConstructMechanisms', {ROCK({non_economic = true})}, nil, {mat_type = 0})
    add('make traction bench', 'ConstructTractionBench', {stock('TABLE'), stock('TRAPPARTS'), stock('CHAIN')})
end

local function glass(add, magma)
    for _, g in ipairs{{'green glass', 'GLASS_GREEN'}, {'clear glass', 'GLASS_CLEAR'}, {'crystal glass', 'GLASS_CRYSTAL'}} do
        local word, mat = g[1], df.builtin_mats[g[2]]
        local function make(words, job, sub)
            local items = {}
            if word == 'green glass' or word == 'clear glass' then
                items[#items + 1] = item{flags1 = {sand_bearing = true}, vector = 'ANY_GLASSABLE'}
            end
            if word ~= 'green glass' then items[#items + 1] = stock('BAR', {mat_type = df.builtin_mats.PEARLASH}) end
            if word == 'crystal glass' then items[#items + 1] = stock('ROUGH', {flags2 = {glass_making = true}}) end
            if not magma then items[#items + 1] = item(FUEL) end
            add(words, job, items, {word}, {mat_type = mat, item_subtype = sub or -1})
        end
        make('make raw ' .. word, 'MakeRawGlass')
        for _, p in ipairs{{'armor stand', 'ConstructArmorStand'}, {'box', 'ConstructChest'}, {'cabinet', 'ConstructCabinet'},
                {'coffin', 'ConstructCoffin'}, {'floodgate', 'ConstructFloodgate'}, {'hatch cover', 'ConstructHatchCover'},
                {'grate', 'ConstructGrate'}, {'toy', 'MakeToy'}, {'portal', 'ConstructDoor'}, {'statue', 'ConstructStatue'},
                {'table', 'ConstructTable'}, {'terrarium', 'MakeCage'}, {'throne', 'ConstructThrone'},
                {'blocks', 'ConstructBlocks'}, {'weapon rack', 'ConstructWeaponRack'}, {'window', 'MakeWindow'},
                {'tube', 'MakePipeSection'}} do
            make(('make %s %s'):format(word, p[1]), p[2])
        end
        make(('make three %s goblets'):format(word), 'MakeGoblet')
        make(('make three %s vials'):format(word), 'MakeFlask')
        for _, t in ipairs(tools(SMALL .. LARGE)) do make(('make %s %s'):format(word, t.def.name), 'MakeTool', t.sub) end
        for _, t in ipairs(permitted('trapcomp_type', 'trapcomps')) do
            make(('make %s %s %s'):format(t.def.adjective, word, t.def.name), 'MakeTrapComponent', t.sub)
        end
    end
    add('collect sand', 'CollectSand', {})
end

local function farmer(add)
    local function flask() return stock('FLASK', {flags1 = {empty = true, glass = true}}) end
    local function plant(flag) return stock('PLANT', {flags1 = {[flag] = true, unrotten = true}}) end
    add('process plants', 'ProcessPlants', {plant('processable')})
    add('process plants (vial)', 'ProcessPlantsVial', {plant('processable_to_vial'), flask()})
    add('process plants (barrel)', 'ProcessPlantsBarrel',
        {plant('processable_to_barrel'), stock('BARREL', {flags1 = {empty = true}})})
    add('make cheese', 'MakeCheese', {item{flags1 = {milk = true, unrotten = true}, vector = 'ANY_COOKABLE'}})
    add('milk animal', 'MilkCreature', {})
    add('shear animal', 'ShearCreature', {})
    add('spin thread', 'SpinThread', {remains('hair_wool')}, nil, nil, 'strand')
end

local function mill(add)
    add('mill plants', 'MillPlants', {stock('PLANT', {flags1 = {millable = true, unrotten = true}}),
                                      stock('BAG', {flags1 = {empty = true}})})
end

local function loom(add)
    add('collect webs', 'CollectWebs',
        {item{item_type = 'THREAD', flags1 = {undisturbed = true}, quantity = 10, min_dimension = 10, vector = 'ANY_WEBS'}})
    local function thread(extra)
        extra.flags1, extra.quantity, extra.min_dimension = {collected = true}, 15000, 15000
        return stock('THREAD', extra)
    end
    for _, w in ipairs{{'weave thread into cloth', 'plant', 'plant'}, {'weave thread into silk', 'silk', 'silk'},
                       {'weave yarn into cloth', 'yarn', 'yarn'}} do
        add(w[1], 'WeaveCloth', {thread{flags2 = {[w[2]] = true}}}, nil, nil, w[3])
    end
    add('weave metal cloth', 'WeaveCloth', {thread{mat_type = 0}}, nil, {mat_type = 0})
end

local function dyer(add)
    local function dye() return item{flags1 = {unrotten = true}, flags2 = {dye = true}, vector = 'ANY_COOKABLE'} end
    add('dye thread', 'DyeThread', {stock('THREAD', {flags1 = {collected = true}, flags2 = {dyeable = true},
        quantity = 15000, min_dimension = 15000}), dye()})
    add('dye cloth', 'DyeCloth', {stock('CLOTH', {flags2 = {dyeable = true}, quantity = 10000, min_dimension = 10000}), dye()})
    add('dye leather', 'DyeLeather', {stock('SKIN_TANNED', {flags2 = {dyeable = true}}), dye()})
end

local function ashery(add)
    local function ash() return stock('BAR', {mat_type = df.builtin_mats.ASH}) end
    add('make lye', 'MakeLye', {ash(), stock('BUCKET', {flags1 = {empty = true}})})
    add('make potash from lye', 'MakePotashFromLye', {item{flags1 = {lye_bearing = true}, vector = 'BARREL'}})
    add('make potash from ash', 'MakePotashFromAsh', {ash()})
end

local function still(add)
    add('extract from plants', 'ExtractFromPlants', {stock('PLANT', {flags1 = {extract_bearing_plant = true, unrotten = true}}),
        stock('FLASK', {flags1 = {empty = true, glass = true}})})
end

local function smelter(add, magma)
    for index, ore in ipairs(raws.inorganics.all) do
        if #ore.metal_ore.mat_index > 0 then
            local items = {stock('BOULDER', {mat_type = 0, mat_index = index})}
            if not magma then items[#items + 1] = item(FUEL) end
            add(('smelt %s ore'):format(ore.material.state_name.Solid), 'SmeltOre', items, nil,
                {mat_type = 0, mat_index = index})
        end
    end
end

local W, F = df.workshop_type, df.furnace_type
-- Built here whole, from the game's menu; the rest of what these offer comes from the raws' reactions.
local own = {
    [df.building_type.Workshop] = {
        [W.MetalsmithsForge] = {forge}, [W.MagmaForge] = {forge, magma = true}, [W.Bowyers] = {bowyer},
        [W.Clothiers] = {clothier}, [W.Leatherworks] = {leatherworks}, [W.Craftsdwarfs] = {craftsdwarf},
        [W.Carpenters] = {carpenter}, [W.Masons] = {mason}, [W.Jewelers] = {jeweler}, [W.Siege] = {siege},
        [W.Mechanics] = {mechanic}, [W.Farmers] = {farmer, also = true}, [W.Quern] = {mill, also = true},
        [W.Millstone] = {mill, also = true}, [W.Loom] = {loom}, [W.Dyers] = {dyer, also = true},
        [W.Ashery] = {ashery, also = true}, [W.Still] = {still, also = true},
    },
    [df.building_type.Furnace] = {
        [F.GlassFurnace] = {glass}, [F.MagmaGlassFurnace] = {glass, magma = true},
        [F.Smelter] = {smelter, also = true}, [F.MagmaSmelter] = {smelter, also = true, magma = true},
        [F.MagmaKiln] = {magma = true, also = true},
    },
}

-- instrument reactions are made up with the world and listed by instrument, not among the civilisation's
-- permitted reactions: those named after its own instruments are its own
local function own_instrument(code)
    for _, i in ipairs(permitted('instrument_type', 'instruments')) do
        local maker = i.def.id:match('^(%S+) ')
        if maker and code:find('MAKE_' .. maker .. ' ', 1, true) == 1 then return true end
    end
    return false
end

-- where DFHack's wording is not the game's
local reworded = {['prepare raw fish'] = 'prepare a raw fish', ['Melt metal object'] = 'melt a metal object'}

local submenu = {INSTRUMENT = 'make instrument', INSTRUMENT_PIECE = 'make instrument piece', MAKE_DYE = 'make dye'}

return function(k)
    local mine = (own[k.type] or {})[k.subtype]
    local list = {}
    local add = builder(list)
    if mine and mine[1] then mine[1](add, mine.magma) end

    local ok, jobs = pcall(workshops.getJobs, k.type, k.subtype, -1)
    for _, j in ipairs(ok and jobs or {}) do
        local code = j.job_fields and j.job_fields.reaction_name
        local reaction = code and code ~= ''
        local category
        if reaction then
            for _, r in ipairs(raws.reactions.reactions) do
                if r.code == code then category = submenu[r.category] break end
            end
        end
        if reaction and (env.permitted(code) or (category and category ~= 'make dye' and own_instrument(code)))
                or not reaction and (not mine or mine.also) and j.job_fields.job_type ~= jt.SmeltOre
                   and not (k.type == df.building_type.Workshop and (k.subtype == W.Dyers or k.subtype == W.Ashery)) then
            if mine and mine.magma then  -- magma is the fuel
                for i = #j.items, 1, -1 do
                    if j.items[i].mat_type == df.builtin_mats.COAL then table.remove(j.items, i) end
                end
            end
            list[#list + 1] = {said = reworded[j.name] or j.name, menu = {category}, job = j}
        end
    end
    local seen, out = {}, {}
    for _, r in ipairs(list) do
        r.name = env.slug(r.said)
        r.said = dfhack.df2utf(r.said)  -- the raws write in the game's own character set
        if not seen[r.name] then
            seen[r.name] = true
            out[#out + 1] = r
        end
    end
    return out
end
