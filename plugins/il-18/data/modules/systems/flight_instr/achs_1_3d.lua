--[[ АЧС-1 aircraft clock (STT artwork Clock): local time hands and sweep seconds.
     Flight-time (top) and stopwatch (bottom) sub-dials stay at zero until the clock buttons are wired. ]]
defineProperty("gauge", "stt_clock_il_v1_0!Clock")
local t = globalProperty("sim/time/local_time_sec")
local ah, am, as = 0, 0, 0
function update()
    local s = get(t)
    ah = (s / 3600 % 12) * 30
    am = (s / 60 % 60) * 6
    as = math.floor(s % 60) * 6
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = get(gauge),
        drivers = { [4160] = {angle = function() return ah end},
                    [4176] = {angle = function() return am end},
                    [4192] = {angle = function() return as end},
                    [4128] = {angle = 0}, [4144] = {angle = 0} } },
}
