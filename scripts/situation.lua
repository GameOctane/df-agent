-- What a player would take in by looking around: short lines for the overseer's prompt. Only what has
-- been discovered. Loaded by overseer.lua.
local env = ...
local u_ = dfhack.units
local o = env.origin

local function name(u) return dfhack.df2utf(u_.getReadableName(u)) end
local function short(u)
  local first = u.name.first_name
  return dfhack.df2utf(first ~= "" and first:gsub("^%l", string.upper) or name(u))
end
local function counts(t)
  local keys = {} for k in pairs(t) do keys[#keys+1] = k end
  table.sort(keys, function(a,b) return t[a] > t[b] or t[a] == t[b] and a < b end)
  local r = {} for _,k in ipairs(keys) do r[#r+1] = t[k]..' '..k end
  return #r > 0 and table.concat(r, ', ') or 'none'
end
local function bump(t,k,n) t[k] = (t[k] or 0) + (n or 1) end
-- the loose goods that get used up and come in kinds, so are worth naming; food and drink have their own lines
local named = {SEEDS=true, WOOD=true, BAR=true, BLOCKS=true, BOULDER=true, CLOTH=true, THREAD=true, SKIN_TANNED=true,
  ROUGH=true, EGG=true, GLOB=true, POWDER_MISC=true, LIQUID_MISC=true, FISH_RAW=true, AMMO=true,
  CORPSEPIECE=true, REMAINS=true}  -- bone, shell, horn, wool and hair: what crafts are made from
-- " [granite 4, chert 2, 3 other kinds 5]"
local function by_name(t)
  local keys = {} for k in pairs(t) do keys[#keys+1] = k end
  table.sort(keys, function(a,b) return t[a] > t[b] or t[a] == t[b] and a < b end)
  local r, rest = {}, 0
  local most = #keys == 5 and 5 or 4  -- one left over is shorter named than summed
  for i,k in ipairs(keys) do
    if i <= most then r[#r+1] = k..' '..t[k] else rest = rest + t[k] end
  end
  if #keys > most then r[#r+1] = (#keys-most)..' other kinds '..rest end
  return ' ['..table.concat(r, ', ')..']'
end

-- What dwarf screens say, word for word. Read off the screens of DF 53.17: the need wordings by NeedType
-- number, the mood words by stress category.
local need_words = {[0]='Socialize', 'Drink alcohol', 'Meditate', 'Stay occupied', 'Be creative', 'Excitement',
  'Learn something', 'Be with family', 'Be with friends', 'Hear eloquence', 'Uphold tradition', 'Self-examination',
  'Make merry', 'Craft object', 'Martial training', 'Practice skill', 'Take it easy', 'Make romance', 'See animal',
  'See great beast', 'Acquire object', 'Eat good meal', 'Fight', 'Cause trouble', 'Argue', 'Be extravagant',
  'Wander', 'Help somebody', 'Think abstractly', 'Admire art'}
local mood_words = {[0]='Miserable', 'Unhappy', 'Displeased', 'Content', 'Pleased', 'Happy', 'Ecstatic'}

-- A prayer need names its god, and the screen shortens a line longer than 32 letters: "to " goes first,
-- then "The ", then vowels inside words from the end.
local function pray_words(god)
  local head, s = 'Unmet need: ', 'Pray to '..god
  local room = 32 - #head
  if #s > room then s = 'Pray '..god end
  if #s > room then s = s:gsub('^Pray The ', 'Pray ') end
  local i = #s
  while #s > room and i > #'Pray ' do
    if s:sub(i,i):find('[aeiou]') and s:sub(i-1,i-1) ~= ' ' then s = s:sub(1,i-1)..s:sub(i+1) end
    i = i - 1
  end
  return dfhack.df2utf(s:sub(1, room))
end

-- The "Unmet need" lines on one dwarf's Overview tab: needs at -1000 focus or lower, the worst of three
-- grades first, six at most, five when the tab also has a "Focused" or "Distracted" line above them. The
-- screens of babies and children list none.
local function overview_needs(u)
  if u_.isBaby(u) or u_.isChild(u) then return {} end
  local unmet = {}
  for i,n in ipairs(u.status.current_soul.personality.needs) do
    local f = n.focus_level
    if f <= -1000 then
      unmet[#unmet+1] = {need=n, at=i, grade = f <= -100000 and 3 or f <= -10000 and 2 or 1}
    end
  end
  table.sort(unmet, function(a,b) return a.grade > b.grade or a.grade == b.grade and a.at < b.at end)
  local p = u.status.current_soul.personality
  local focus = p.undistracted_focus > 0 and p.current_focus * 100 // p.undistracted_focus or 100
  local room = (focus <= 80 or focus >= 120) and 5 or 6
  local r = {}
  for k = 1, math.min(room, #unmet) do
    local n = unmet[k].need
    if n.id == df.need_type.PrayOrMeditate and n.deity_id >= 0 then
      local god = df.historical_figure.find(n.deity_id)
      if god then r[#r+1] = pray_words(dfhack.translation.translateName(god.name, true)) end
    else
      r[#r+1] = need_words[n.id]  -- nothing for a need whose wording was never read
    end
  end
  return r
end

local function screen_tallies()
  local citizens = u_.getCitizens()
  local moods, needs = {}, {}
  for _,u in ipairs(citizens) do
    bump(moods, u_.getStressCategory(u))
    local said = {}
    for _,words in ipairs(overview_needs(u)) do
      if not said[words] then said[words] = true bump(needs, words) end
    end
  end
  local out, m = {}, {}
  for c = 6,0,-1 do if moods[c] then m[#m+1] = moods[c]..' '..mood_words[c] end end
  if #m > 0 then out[#out+1] = 'Mood: '..table.concat(m, ', ')..'.' end
  local keys = {} for k in pairs(needs) do keys[#keys+1] = k end
  table.sort(keys, function(a,b) return needs[a] > needs[b] or needs[a] == needs[b] and a < b end)
  local r = {}
  for i = 1, math.min(5, #keys) do r[i] = ('%s (%d of %d dwarves)'):format(keys[i], needs[keys[i]], #citizens) end
  if #r > 0 then out[#out+1] = 'Unmet need: '..table.concat(r, ', ')..'.' end
  return out
end

-- The lines a dwarf's Health > Status tab writes, for the troubles read off it in DF 53.17 by setting each
-- on a test dwarf. A scar, a bruise or being drunk reads "No health problems" there, so none is "hurt".
local function health(u)
  local said = {}
  local function add(s) said[#said+1] = s end
  local bleeding = 0
  for _,w in ipairs(u.body.wounds) do
    for _,p in ipairs(w.parts) do bleeding = bleeding + math.max(p.bleeding, 0) end
  end
  if bleeding >= 10 then add('Heavy bleeding') elseif bleeding > 0 then add('Bleeding') end
  if u.body.blood_max > 0 and u.body.blood_count * 100 // u.body.blood_max < 50 then add('Faint') end
  if u.counters.pain >= 100 then add('Extreme pain') end
  if u.counters.winded > 0 then add('Winded') end
  local c, s = u.counters2, u.status2
  if c.paralysis >= 100 then add('Paralyzed') end
  if c.fever >= 100 then add('Serious fever') end
  if c.exhaustion >= 6000 then add('Exhausted') elseif c.exhaustion >= 4000 then add('Over-exerted') end
  if s.limbs_stand_count < s.limbs_stand_max then add('Ability to stand lost') end
  if s.limbs_grasp_count < s.limbs_grasp_max then
    add(s.limbs_grasp_count == 0 and 'Ability to grasp lost' or 'Ability to grasp somewhat impaired')
  end
  return said
end

-- What the top of a dwarf's Overview tab says in a mood, by mood_type number. 0-4 are the strange moods,
-- 5-7 insanity, 9 shock. (8 is a baby's own "mood" and says nothing.)
local mood_says = {[0]='Has the aspect of one fey!', 'Peculiarly secretive...', 'Possessed by unknown forces!',
  'Brooding darkly...', 'Has a horrible fell look!', 'Stricken by melancholy...', 'Running around babbling!',
  'In a berserk rage!', [9]='Staring off into space...'}

-- the fort's own who have lost their minds: no longer citizens, still walking about under their names
local function insane()
  local found = {}
  for _,u in ipairs(df.global.world.units.active) do
    if u.mood >= 5 and u.mood <= 7 and u_.isAlive(u) and not u_.isHidden(u) and u_.isOwnGroup(u) then
      found[#found+1] = u
    end
  end
  return found
end

-- the zones menu's names
local zone_names = {MeetingHall='Meeting Area', Bedroom='Bedroom', DiningHall='Dining Hall', Pen='Pen/Pasture',
  Pond='Pit/Pond', WaterSource='Water Source', Dungeon='Dungeon', FishingArea='Fishing', SandCollection='Sand',
  Office='Office', Dormitory='Dormitory', Barracks='Barracks', ArcheryRange='Archery Range', Dump='Garbage Dump',
  AnimalTraining='Animal Training', Tomb='Tomb', PlantGathering='Gather Fruit', ClayCollection='Clay'}

local function job_name(job)  -- a job ordered without a material has none to name
  return (dfhack.job.getName(job):gsub('[Uu]nknown material ', ''))
end

-- What clicking a well says. The game calls it operational with water three deep or more under it.
local function well_works(b)
  for z = b.z-1, 0, -1 do
    local d = dfhack.maps.getTileFlags(b.centerx, b.centery, z)
    if not d then return false end
    if d.flow_size >= 3 and not d.liquid_type then return true end
    local shape = df.tiletype.attrs[dfhack.maps.getTileType(b.centerx, b.centery, z)].shape
    if shape ~= df.tiletype_shape.EMPTY and shape ~= df.tiletype_shape.RAMP_TOP then return false end
  end
  return false
end

local function wells()
  local works, dry, all = 0, 0, 0
  for _,b in ipairs(df.global.world.buildings.all) do
    if b:getType() == df.building_type.Well and b:getBuildStage() == b:getMaxBuildStage() then
      all = all + 1
      if well_works(b) then works = works + 1 else dry = dry + 1 end
    end
  end
  local r = {}
  if dry > 0 then r[#r+1] = ('The well is dry. (%d of %d wells)'):format(dry, all) end
  if works > 0 then r[#r+1] = ('The well is operational. (%d of %d wells)'):format(works, all) end
  return r
end

-- The creatures list writes this under every grazing animal, pastured or not.
local function grazers()
  local kinds = {}
  for _,u in ipairs(df.global.world.units.active) do
    if u_.isAlive(u) and u_.isTame(u) and u_.isFortControlled(u) and u_.isGrazer(u) then
      bump(kinds, u_.getRaceReadableName(u):lower())
    end
  end
  if not next(kinds) then return {} end
  return {'Grazer: requires pasture ('..counts(kinds)..').'}
end

-- An item's own screen says how worn it is. Ours: on the ground, in a building or on a dwarf.
local function worn()
  local words = {'showing some wear', 'heavily worn', 'mangled'}
  local found = {{}, {}, {}}
  for _,i in ipairs(df.global.world.items.other.IN_PLAY) do
    local f = i.flags
    local level = not (f.trader or f.removed or f.garbage_collect or f.hostile) and i:getWear() or 0
    if level > 0 then
      local holder = f.in_inventory and dfhack.items.getHolderUnit(i)
      local x,y,z = dfhack.items.getPosition(i)
      local d = x and dfhack.maps.getTileFlags(x,y,z)
      local t = i:getType()
      if d and not d.hidden and (not holder or u_.isCitizen(holder))
          and t ~= df.item_type.CORPSE and t ~= df.item_type.CORPSEPIECE and t ~= df.item_type.REMAINS then
        bump(found[math.min(level, 3)], dfhack.df2utf(dfhack.items.getDescription(i, 0, false)), i:getStackSize())
      end
    end
  end
  local r = {}
  for level = 3,1,-1 do
    if next(found[level]) then r[#r+1] = 'Items '..words[level]..by_name(found[level])..'.' end
  end
  return r
end

return function()
local W = df.global.world
local out = {}
local function line(s) out[#out+1] = s end
local month = df.global.cur_year_tick // 33600
local season = ({'spring','summer','autumn','winter'})[df.global.cur_season+1]
line(('Date: %s %s, year %d.'):format(({'early','mid','late'})[month%3+1], season, df.global.cur_year))

local read_thoughts, thought = pcall(function() return assert(loadfile(dfhack.getDFPath()..'/agent/thoughts.lua'))() end)
local small = #u_.getCitizens() <= 10
local doing = {}
for _,u in ipairs(u_.getCitizens()) do
  local c = u.counters2
  local state = {}
  if c.thirst_timer >= 25000 then state[#state+1]='thirsty' end
  if c.hunger_timer >= 50000 then state[#state+1]='hungry' end
  if c.sleepiness_timer >= 57600 then state[#state+1]='drowsy' end
  local fine, troubles = pcall(health, u)
  if fine then for _,s in ipairs(troubles) do state[#state+1]=s end end
  if mood_says[u.mood] then state[#state+1] = mood_says[u.mood] end
  local job = u.job.current_job and job_name(u.job.current_job) or 'no job'
  if small then
    line(('Dwarf %s (%s): %s%s'):format(short(u), u_.getProfessionName(u), job,
      #state > 0 and '; '..table.concat(state, ', ') or ''))
  else
    bump(doing, job:lower())
    for _,s in ipairs(state) do bump(doing, s) end
  end
end
if not small then line('Dwarves are: '..counts(doing)..'.') end
local young = {}
for _,u in ipairs(u_.getCitizens()) do
  if u_.isBaby(u) or u_.isChild(u) then bump(young, dfhack.df2utf(u_.getProfessionName(u))) end
end
if next(young) then line(('Of your %d dwarves: %s.'):format(#u_.getCitizens(), counts(young))) end
local mad_ok, mad = pcall(insane)
if mad_ok then
  for _,u in ipairs(mad) do
    line(('Dwarf %s (%s): %s'):format(short(u), dfhack.df2utf(u_.getProfessionName(u)), mood_says[u.mood]))
  end
end
local read, tallies = pcall(screen_tallies)  -- any trouble leaves these lines out, never the whole look
if read then for _,s in ipairs(tallies) do line(s) end end
for _,look in ipairs({wells, grazers, worn}) do
  local ok, said = pcall(look)
  if ok then for _,s in ipairs(said) do line(s) end end
end

-- who does the skilled jobs (Labor screen)
local jobs = {}
for _,w in ipairs(df.global.plotinfo.labor_info.work_details) do
  local mode = df.work_detail_mode[w.flags.mode]
  if mode ~= 'EverybodyDoesThis' then
    local n = 0
    for _,id in ipairs(w.assigned_units) do
      local u = df.unit.find(id) if u and u_.isAlive(u) and u_.isCitizen(u) then n = n + 1 end
    end
    jobs[#jobs+1] = ('%s %d'):format(dfhack.df2utf(w.name):lower(), mode == 'NobodyDoesThis' and 0 or n)
  end
end
do  -- mining needs a pick and tree felling an axe; count them wherever they are, in hand or not
  local picks, axes = 0, 0
  for _,i in ipairs(W.items.other.WEAPON) do
    local f = i.flags
    if not (f.trader or f.removed or f.garbage_collect or f.hostile or f.forbid) then
      if i.subtype.skill_melee == df.job_skill.MINING then picks = picks + 1
      elseif i.subtype.skill_melee == df.job_skill.AXE then axes = axes + 1 end
    end
  end
  line(('Tools: %d picks (for digging), %d axes (for felling trees).'):format(picks, axes))
end
line('Jobs only some may do (living dwarves assigned): '..table.concat(jobs, ', ')..'. All other jobs: everybody.')

local ghosts = {}
for _,u in ipairs(W.units.active) do
  if u.flags3.ghostly and not u.flags1.inactive then ghosts[#ghosts+1] = short(u) end
end
if #ghosts > 0 then line('Ghosts haunting: '..#ghosts..' ('..table.concat(ghosts, ', ')..').') end

local tame, wild = {}, {}
for _,u in ipairs(W.units.active) do
  local mad_one = u.mood >= 5 and u.mood <= 7 and u_.isOwnGroup(u)  -- told above, by name
  if u_.isAlive(u) and not u_.isHidden(u) and not u_.isCitizen(u) and not u.flags3.ghostly and not mad_one then
    local race = u_.getRaceReadableName(u):lower()
    if u_.isTame(u) and u_.isFortControlled(u) then bump(tame, race) else bump(wild, race) end
  end
end
line('Your animals: '..counts(tame)..'.')
do  -- the flag a player sees on an animal: ordered slaughtered, and still walking around
  local marked = {}
  for _,u in ipairs(W.units.active) do
    if u.flags2.slaughter and u_.isAlive(u) and u_.isFortControlled(u) then bump(marked, u_.getRaceReadableName(u):lower()) end
  end
  if next(marked) then line('Marked for slaughter, still waiting (not butchered): '..counts(marked)..'.') end
end
line('Other creatures in sight: '..counts(wild)..'.')

local bodies = {}
for _,i in ipairs(W.items.other.ANY_CORPSE) do
  local x,y,z = dfhack.items.getPosition(i)
  local d = x and dfhack.maps.getTileFlags(x,y,z)
  if d and not d.hidden and i:getType() == df.item_type.CORPSE and not i.flags.in_building and not i.flags.removed then
    local u = i.unit_id and df.unit.find(i.unit_id)
    bump(bodies, u and u_.isOwnGroup(u) and 'dwarf bodies' or 'animal bodies')
  end
end
if next(bodies) then line('Lying unburied: '..counts(bodies)..'.') end

local stock, type_of, kinds, inedible, forbid, rot, empty_barrels = {}, {}, {}, {}, 0, 0, 0
for _,i in ipairs(W.items.other.IN_PLAY) do
  local f = i.flags
  local x,y,z = dfhack.items.getPosition(i)
  local d = x and dfhack.maps.getTileFlags(x,y,z)
  if d and not d.hidden and not (f.trader or f.removed or f.garbage_collect or f.in_building or f.construction) then
    if f.rotten then rot = rot + i:getStackSize()
    elseif f.forbid then forbid = forbid + i:getStackSize()
    elseif not (f.in_inventory and dfhack.items.getHolderUnit(i)) then
      local t = df.item_type[i:getType()]
      if t ~= 'CORPSE' then  -- whole bodies are told above
        local called = (t == 'WEAPON' or t == 'TOOL') and env.names.of_subtype(i.subtype) or env.names.category(i:getType())
        bump(stock, called, i:getStackSize())
        if t == 'BARREL' and #dfhack.items.getContainedItems(i) == 0 then empty_barrels = empty_barrels + 1 end
        type_of[called] = t
        local plant = t == 'PLANT' or t == 'PLANT_GROWTH'
        if plant or named[t] then
          kinds[called] = kinds[called] or {}
          bump(kinds[called], env.kind_name(i), i:getStackSize())
          if plant and not dfhack.matinfo.decode(i).material.flags.EDIBLE_RAW then inedible[called] = true end
        end
      end
    end
  end
end
-- as the Stocks screen puts it, the name and then the number: "mechanisms 31, anvils 1"
local keys = {} for k in pairs(stock) do keys[#keys+1] = k end
table.sort(keys, function(a,b) return stock[a] > stock[b] or stock[a] == stock[b] and a < b end)
local goods = {}
for _,k in ipairs(keys) do
  local each = kinds[k] and (named[type_of[k]] or inedible[k]) and by_name(kinds[k]) or ''
  goods[#goods+1] = k..' '..stock[k]..each..(type_of[k] == 'BARREL' and (' (%d empty)'):format(empty_barrels) or '')
end
line('All loose goods: '..(#goods > 0 and table.concat(goods, ', ') or 'none')..('. Forbidden: %d. Rotten: %d.'):format(forbid, rot))

local water = {}
for _,bl in ipairs(W.map.map_blocks) do
  if bl.map_pos.z >= o.z - 12 and bl.map_pos.z <= o.z + 2 then  -- the levels reported; all 180 is too slow
  for x=0,15 do for y=0,15 do
    local d = bl.designation[x][y]
    if d.flow_size > 0 and not d.hidden and not d.liquid_type then
      local dz = bl.map_pos.z - o.z
      local px,py = bl.map_pos.x+x, bl.map_pos.y+y
      local e = water[dz] or {n=0,best=1e9} water[dz] = e
      e.n = e.n + 1
      local dist = math.abs(px-o.x)+math.abs(py-o.y)
      if dist < e.best then e.best, e.dx, e.dy = dist, px-o.x, py-o.y end
    end
  end end
  end
end
local w = {}
for dz = 2,-12,-1 do
  local e = water[dz]
  if e then
    w[#w+1] = ('%s: %d tiles, nearest %d %s %d %s'):format(
      dz == 0 and 'ground level' or math.abs(dz)..(dz<0 and ' down' or ' up'), e.n,
      math.abs(e.dy), e.dy<0 and 'north' or 'south', math.abs(e.dx), e.dx<0 and 'west' or 'east')
  end
end
line('Water seen: '..(#w>0 and table.concat(w,'; ') or 'none')..'.')

local waiting, idle_jobs, susp = {}, {}, {}
local l = W.jobs.list.next
while l do
  local j = l.item
  if j.flags.suspend then bump(susp, job_name(j):lower())
  elseif not dfhack.job.getWorker(j) then bump(waiting, df.job_type.attrs[j.job_type].caption or df.job_type[j.job_type]) end
  l = l.next
end
line('Ordered, nobody working on it yet: '..counts(waiting)..'.')
do  -- what is marked on the map and still not done, as a player sees it
    local tiles = {}
    for _,block in ipairs(W.map.map_blocks) do
        if block.flags.designated then
            for x=0,15 do for y=0,15 do
                local d = block.designation[x][y]
                if d.dig ~= df.tile_dig_designation.No then
                    local a = df.tiletype.attrs[block.tiletype[x][y]]
                    bump(tiles, a.material == df.tiletype_material.TREE and 'trees to fell'
                        or (a.shape == df.tiletype_shape.SHRUB or a.shape == df.tiletype_shape.SAPLING) and 'plants to gather'
                        or 'tiles to dig')
                end
                if d.smooth > 0 then bump(tiles, 'tiles to smooth or engrave') end
            end end
        end
    end
    if next(tiles) then line('Marked, not yet done: '..counts(tiles)..'.') end
    local dumping = 0
    for _,i in ipairs(W.items.other.IN_PLAY) do
        if i.flags.dump and not i.flags.removed then dumping = dumping + 1 end
    end
    if dumping > 0 then line('Marked for dumping, not yet moved: '..dumping..' things.') end
    for _,b in ipairs(df.global.plotinfo.burrows.list) do
        if #b.units > 0 then line(('Confined to a burrow: %d dwarves.'):format(#b.units)) end
    end
end
if next(susp) then line('Suspended: '..counts(susp)..'.') end

local areas = {}
for _,b in ipairs(W.buildings.all) do
  if b:getType() == df.building_type.Civzone then bump(areas, (zone_names[df.civzone_type[b.type]] or df.civzone_type[b.type])..' zone')
  elseif b:getType() == df.building_type.Stockpile then bump(areas, 'stockpile') end
end
line('Zones and stockpiles: '..counts(areas)..'.')

local places = {}
for _,b in ipairs(dfhack.world.getCurrentSite().buildings) do
  local kind = tostring(b._type):match('abstract_building_([%a_]-)st>')
  if kind then places[#places+1] = (kind:gsub('inn_tavern', 'tavern')) end
end
if #places > 0 then line('Locations: '..table.concat(places, ', ')..'.') end

local pos = {}
for _,u in ipairs(u_.getCitizens()) do
  for _,p in ipairs(u_.getNoblePositions(u) or {}) do pos[#pos+1] = p.position.code:lower():gsub('_',' ')..' '..short(u) end
end
line('Positions: '..(#pos>0 and table.concat(pos,', ') or 'none filled')..'.')

-- What the dwarves' Thoughts tabs say about their living conditions: the thoughts that ask for a bed, chair,
-- table, well, dining room or rooms. Counted as the tab shows them, under "Recent thoughts" (the game drops a
-- thought from that list after a season, 100800 ticks; the Memories tab is not looked at), one line per
-- sentence the tab writes, with how many dwarves have it.
local living = {SleptGrass=1, SleptDirt=1, SleptMud=1, SleptFloor=1, SleptRocks=1, SleptRoughFloor=1, SleptIce=1,
  SleptDriftwood=1, LackBedroom=1, NoRooms=1, LackChairs=1, LackTables=1, CrowdedTables=1, NoDining=1, LackWell=1}
pcall(function()
  if not read_thoughts then return end
  local now = df.global.cur_year*403200+df.global.cur_year_tick
  local who = {}
  for _,u in ipairs(u_.getCitizens()) do
    local mine = {}
    for _,e in ipairs(u.status.current_soul.personality.emotions) do
      local fine, words = pcall(function()
        if e.type < 0 or now - (e.year*403200+e.year_tick) >= 100800 then return end
        if not living[df.unit_thought_type[e.thought] or ''] then return end
        return thought(e)
      end)
      if fine and words then mine[words] = true end
    end
    for words in pairs(mine) do who[words] = (who[words] or 0) + 1 end
  end
  local keys = {}
  for k in pairs(who) do keys[#keys+1] = k end
  table.sort(keys, function(a,b) return who[a] > who[b] or who[a] == who[b] and a < b end)
  local r = {}
  for _,k in ipairs(keys) do r[#r+1] = who[k]..(who[k] == 1 and ' dwarf: ' or ' dwarves: ')..k end
  line('Living conditions, in the words of their Thoughts tabs: '..(#r > 0 and table.concat(r, '; ') or 'nothing recent')..'.')
end)

-- one dwarf's recent thoughts and unmet needs, in the words of its Thoughts and Overview tabs
local function feelings(u)
  local em, got, said, seen = u.status.current_soul.personality.emotions, {}, {}, {}
  local now = df.global.cur_year*403200+df.global.cur_year_tick
  for i=#em-1,0,-1 do
    local e = em[i]
    if #got == 4 then break end
    -- "didn't feel anything" is left out
    if read_thoughts and e.type >= 0 and now - (e.year*403200+e.year_tick) < 100800 and not seen[e.thought] then
      local fine, words = pcall(thought, e)
      if fine and words and u.sex == 0 then  -- the table is written in the masculine
        for his, her in pairs{he='she', his='her', him='her', himself='herself'} do
          words = words:gsub('%f[%a]'..his..'%f[%A]', her)
        end
      end
      if fine and words and not said[words] then
        seen[e.thought], said[words] = true, true
        got[#got+1] = words
      end
    end
  end
  local text = ('Thoughts of %s: %s.'):format(short(u), #got>0 and table.concat(got,'; ') or 'nothing recent')
  if u_.isBaby(u) or u_.isChild(u) then return text end  -- their screens list no needs
  local needs = {table.unpack(overview_needs(u), 1, 3)}
  return text..' Unmet need: '..(#needs>0 and table.concat(needs,', ') or 'none')..'.'
end
if small then
  for _,u in ipairs(u_.getCitizens()) do
    local fine, text = pcall(feelings, u)
    if fine then line(text) end
  end
end
return out
end
