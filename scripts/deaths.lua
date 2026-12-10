-- Creatures lying dead where the dwarves could see them, for the news and the chronicle. The game does not
-- announce these. Undiscovered places are left out, and so are our own dwarves, whose deaths it does announce.
-- Prints one "id|text" line each. Reads only.
for _, u in ipairs(df.global.world.units.active) do
    local ours = u.race == df.global.plotinfo.race_id and u.civ_id == df.global.plotinfo.civ_id
    local pos = xyz2pos(dfhack.units.getPosition(u))
    local seen = dfhack.units.isDead(u) and pos.x >= 0 and dfhack.maps.getTileFlags(pos)
    if seen and not seen.hidden and not ours then
        local kind = dfhack.df2utf(dfhack.units.getReadableName(u)):lower():gsub(' %(tame%)', '')
        local nick = dfhack.df2utf(u.name.nickname)
        local who = nick ~= '' and ('%s (%s)'):format(nick, kind)
            or (kind:find('^[aeiou]') and 'an ' or 'a ') .. kind
        print(('%d|%s was found dead'):format(u.id, who))
    end
end
