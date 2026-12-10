-- Slaughter, memorials and taking orders back. Loaded by overseer.lua. Names only: no advice.
local env = ...
local utils = require('utils')
local offer, actions, reply, options = env.offer, env.actions, env.reply, env.options

local function livestock()  -- [race] = the fort's animals that are nobody's pet and not already marked
    local found = {}
    for _, u in ipairs(df.global.world.units.active) do
        if dfhack.units.isAlive(u) and dfhack.units.isTame(u) and dfhack.units.isFortControlled(u)
                and not dfhack.units.isCitizen(u) and not dfhack.units.isPet(u) and not u.flags2.slaughter then
            local race = dfhack.units.getRaceReadableNameById(u.race):lower()
            found[race] = found[race] or {}
            table.insert(found[race], u)
        end
    end
    return found
end

local function slug(text) return (text:gsub('[^%w]+', '_')) end

function actions.slaughter(race)
    for name, list in pairs(livestock()) do
        if slug(name) == race then
            list[1].flags2.slaughter = true
            return reply(true, 'marked one ' .. name .. ' for slaughter')
        end
    end
    reply(false, 'no such animal to slaughter')
end

-- dead dwarves with no memorial slab yet, ghosts first
local function unremembered()
    local done = {}
    for _, i in ipairs(df.global.world.items.other.SLAB) do
        if i.engraving_type == df.slab_engraving_type.Memorial then done[i.topic] = true end
    end
    for _, j in utils.listpairs(df.global.world.jobs.list) do
        if j.job_type == df.job_type.EngraveSlab then done[j.specdata.hist_figure_id] = true end
    end
    local found = {}
    for _, u in ipairs(df.global.world.units.all) do
        if dfhack.units.isOwnGroup(u) and dfhack.units.isDead(u) and u.hist_figure_id >= 0
                and not done[u.hist_figure_id] then
            found[#found + 1] = u
        end
    end
    table.sort(found, function(a, b)
        if a.flags3.ghostly ~= b.flags3.ghostly then return a.flags3.ghostly end
        return a.id < b.id
    end)
    return found
end

local function bench()  -- a finished workshop where slabs are engraved
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getType() == df.building_type.Workshop and #b.jobs < 5 and b:getBuildStage() == b:getMaxBuildStage()
                and (b.type == df.workshop_type.Masons or b.type == df.workshop_type.Craftsdwarfs) then
            return b
        end
    end
end

function actions.memorial()
    local dead, b = unremembered()[1], bench()
    if not dead then return reply(false, 'nobody to remember') end
    if not b then return reply(false, "no mason's or craftsdwarf's workshop") end
    local job = df.job:new()
    job.job_type = df.job_type.EngraveSlab
    job.pos = xyz2pos(b.centerx, b.centery, b.z)
    job.specdata.hist_figure_id = dead.hist_figure_id
    job.general_refs:insert('#', {new = df.general_ref_building_holderst, building_id = b.id})
    local want = df.job_item:new()
    want.item_type, want.vector_id, want.quantity = df.item_type.SLAB, df.job_item_vector_id.SLAB, 1
    job.job_items.elements:insert('#', want)
    b.jobs:insert('#', job)
    dfhack.job.linkIntoWorld(job, true)
    dfhack.job.checkBuildingsNow()
    reply(true, 'ordered a memorial slab for ' .. dfhack.df2utf(dfhack.units.getReadableName(dead)))
end

local function plant(block, x, y)  -- a mark on a tree or shrub is for felling or gathering
    local a = df.tiletype.attrs[block.tiletype[x][y]]
    return a.material == df.tiletype_material.TREE or a.material == df.tiletype_material.MUSHROOM
        or a.shape == df.tiletype_shape.SHRUB or a.shape == df.tiletype_shape.SAPLING
end

local function marked()  -- tiles marked for digging and not yet dug
    local found = {}
    for _, block in ipairs(df.global.world.map.map_blocks) do
        if block.flags.designated then
            for x = 0, 15 do
                for y = 0, 15 do
                    local d = block.designation[x][y]
                    if d.dig ~= df.tile_dig_designation.No and not plant(block, x, y) then found[#found + 1] = d end
                end
            end
        end
    end
    return found
end

function actions.cancel_digging()
    local n = 0
    for _, block in ipairs(df.global.world.map.map_blocks) do
        for x = 0, 15 do
            for y = 0, 15 do
                if block.designation[x][y].dig ~= df.tile_dig_designation.No and not plant(block, x, y) then
                    block.designation[x][y].dig = df.tile_dig_designation.No
                    n = n + 1
                end
            end
        end
    end
    local jobs = {}
    for _, j in utils.listpairs(df.global.world.jobs.list) do
        if df.job_type[j.job_type]:find('^Dig') or df.job_type[j.job_type]:find('Stair')
                or j.job_type == df.job_type.CarveRamp then jobs[#jobs + 1] = j end
    end
    for _, j in ipairs(jobs) do dfhack.job.removeJob(j) end
    reply(n + #jobs > 0, n + #jobs > 0 and 'digging orders cancelled' or 'nothing is marked')
end

local function suspended()
    local found = {}
    for _, j in utils.listpairs(df.global.world.jobs.list) do
        if j.flags.suspend then found[#found + 1] = j end
    end
    return found
end

local function unbuilt()
    local found = {}
    for _, b in ipairs(df.global.world.buildings.all) do
        if b:getBuildStage() < b:getMaxBuildStage() and b:getType() ~= df.building_type.Wagon then
            found[#found + 1] = b
        end
    end
    return found
end

function actions.cancel_building()
    local list = unbuilt()
    for _, b in ipairs(list) do dfhack.buildings.deconstruct(b) end
    reply(#list > 0, ('took back %d buildings not yet built'):format(#list))
end

function actions.resume()
    local list = suspended()
    for _, j in ipairs(list) do j.flags.suspend = false end
    reply(#list > 0, ('resumed %d suspended jobs'):format(#list))
end

return function()
    local names = {}
    for name in pairs(livestock()) do names[#names + 1] = name end
    table.sort(names)
    for _, name in ipairs(names) do offer({'dwarves', 'animals'}, 'slaughter a ' .. name, 'slaughter', slug(name)) end
    local dead = unremembered()[1]
    if dead and bench() then  -- a task of a workshop, listed only where there is one
        offer({'make'}, 'engrave a memorial slab for ' .. dfhack.df2utf(dfhack.units.getReadableName(dead)), 'memorial')
    end
    if #suspended() > 0 then offer({'build'}, 'resume the suspended work', 'resume') end
    if #marked() > 0 then offer({'dig'}, 'cancel all digging orders', 'cancel_digging') end
    if #unbuilt() > 0 then offer({'build'}, 'take back the buildings not yet built', 'cancel_building') end
end
