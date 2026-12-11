-- Who the fort's dwarves are, for the chronicle only: a few things a player can read on a dwarf's own screen.
-- Prints one "@name|trade|detail; detail; detail" line each, the living and the dead. Reads only.

-- facet = {when very high, when very low}. Facets not listed are passed over.
local temper = {
    LOVE_PROPENSITY = {'quick to love', 'slow to love'},
    HATE_PROPENSITY = {'quick to hate', 'slow to hate'},
    ENVY_PROPENSITY = {'often envious', 'free of envy'},
    CHEER_PROPENSITY = {'cheerful', 'seldom joyful'},
    DEPRESSION_PROPENSITY = {'prone to gloom', 'rarely downcast'},
    ANGER_PROPENSITY = {'quick to anger', 'slow to anger'},
    ANXIETY_PROPENSITY = {'a worrier', 'calm under strain'},
    STRESS_VULNERABILITY = {'easily shaken', 'hard to shake'},
    GREED = {'greedy', 'without greed'},
    IMMODERATION = {'given to excess', 'temperate'},
    VIOLENT = {'fond of a brawl', 'no friend of fighting'},
    PERSEVERANCE = {'stubbornly persistent', 'quick to give up'},
    WASTEFULNESS = {'wasteful', 'thrifty'},
    DISCORD = {'a lover of discord', 'a lover of harmony'},
    FRIENDLINESS = {'warmly friendly', 'a quarreller'},
    POLITENESS = {'very polite', 'rude'},
    DISDAIN_ADVICE = {'deaf to advice', 'eager for advice'},
    BRAVERY = {'fearless', 'fearful'},
    CONFIDENCE = {'sure of success', 'full of self-doubt'},
    VANITY = {'vain', 'careless of looks'},
    AMBITION = {'ambitious', 'without ambition'},
    GRATITUDE = {'grateful for kindness', 'ungrateful'},
    IMMODESTY = {'showy', 'modest'},
    HUMOR = {'full of jokes', 'humourless'},
    VENGEFUL = {'vengeful', 'forgiving'},
    PRIDE = {'proud', 'humble'},
    CRUELTY = {'cruel', 'merciful'},
    SINGLEMINDED = {'single-minded', 'easily distracted'},
    HOPEFUL = {'hopeful', 'expecting the worst'},
    CURIOUS = {'curious', 'incurious'},
    BASHFUL = {'bashful', 'shameless'},
    PRIVACY = {'private', 'an open book'},
    PERFECTIONIST = {'a perfectionist', 'careless in work'},
    CLOSEMINDED = {'closed-minded', 'open-minded'},
    TOLERANT = {'tolerant of differences', 'intolerant of differences'},
    ALTRUISM = {'glad to help others', 'unwilling to help others'},
    DUTIFULNESS = {'dutiful', 'resentful of duty'},
    THOUGHTLESSNESS = {'acts without thinking', 'thinks before acting'},
    ORDERLINESS = {'tidy', 'messy'},
    TRUST = {'trusting', 'distrustful'},
    GREGARIOUSNESS = {'loves company', 'likes to be alone'},
    ASSERTIVENESS = {'forceful', 'meek'},
    ACTIVITY_LEVEL = {'always busy', 'unhurried'},
    EXCITEMENT_SEEKING = {'a seeker of thrills', 'wary of excitement'},
    IMAGINATION = {'a daydreamer', 'practical'},
    ART_INCLINED = {'moved by art', 'unmoved by art'},
}

local function text(s) return dfhack.df2utf(s) end
local function name(u) return text(dfhack.translation.translateName(dfhack.units.getVisibleName(u))) end

local function trait(soul)  -- the strongest one, if any is strong
    local best, far = nil, 25
    for i, v in ipairs(soul.personality.traits) do
        local words = temper[df.personality_facet_type[i]]
        if words and math.abs(v - 50) > far then
            best, far = words[v > 50 and 1 or 2], math.abs(v - 50)
        end
    end
    return best
end

local function skill(soul)
    local best
    for _, s in ipairs(soul.skills) do
        if s.rating > 0 and (not best or s.rating > best.rating
                or s.rating == best.rating and s.experience > best.experience) then
            best = s
        end
    end
    if not best then return nil end
    local what = df.job_skill.attrs[best.id].caption:lower()
    return (best.rating >= 6 and 'skilled at ' or 'best at ') .. what
end

local function liking(soul)  -- a creature if there is one, else a material
    local material
    for _, p in ipairs(soul.preferences) do
        local kind = df.unitpref_type[p.type]
        if kind == 'LikeCreature' then
            return 'fond of ' .. text(df.creature_raw.find(p.creature_id).name[1])
        elseif kind == 'LikeMaterial' and not material then
            local m = dfhack.matinfo.decode(p.mattype, p.matindex)
            material = m and 'likes ' .. text(m:toString())
        end
    end
    return material
end

local function spouse(u)
    local other = df.unit.find(u.relationship_ids.Spouse)
    return other and 'married to ' .. name(other)
end

local function try(f, x)
    local ok, found = pcall(f, x)
    return ok and found or nil
end

local fort = df.global.plotinfo
for _, u in ipairs(df.global.world.units.all) do
    pcall(function()
        local ours = u.race == fort.race_id and u.civ_id == fort.civ_id
            and not (u.flags1.merchant or u.flags1.diplomat or u.flags1.forest or u.flags2.visitor)
        if not ours or not (dfhack.units.isCitizen(u, true) or dfhack.units.isDead(u)) then return end
        local who, soul = name(u), u.status.current_soul
        if who == '' or not soul then return end
        local found = {}
        for _, detail in ipairs({try(trait, soul) or false, try(skill, soul) or false,
                                 try(spouse, u) or try(liking, soul) or false}) do
            if detail then found[#found + 1] = detail end
        end
        print(('@%s|%s|%s'):format(who, text(dfhack.units.getProfessionName(u)):lower(), table.concat(found, '; ')))
    end)
end
