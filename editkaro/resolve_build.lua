--[[ EditKaro: build the edit in DaVinci Resolve with one click (0.10.2: Lua).

`python run.py export <project>` puts this script in Resolve's Scripts folder (Utility: listed on every page) and
writes the project's resolve/edit.setting (the plan, one Lua table). In Resolve: open (or make) a project, then Workspace > Scripts > EditKaro.
It builds a new timeline from your latest export: your clips on V1/A1 with their zooms (punch-ins) set in the
Inspector, B-roll on V2 (side pictures in their box, purple cards where a picture is still needed), text pop-ups on
V3, the logo on V4, the music bed on A2, sound effects on A3, and every marker with its colour, note and length.
Nothing in your project is deleted. Workspace > Console shows what it did.

Lua, because every Resolve runs Lua scripts from its menu; some (the owner's free Resolve 21.2 on Linux) list no
Python scripts at all. The same steps as editkaro/resolve_build.py (the Python version, kept for running from a
terminal with Resolve Studio).
]]

local POINTER = [==[{{POINTER}}]==]
-- the latest export's plan, written into this script by `export` (0.10.2: some Resolve versions give scripts no way
-- to read files at all; a plan inside the script needs none)
local EMBEDDED_PLAN = {{PLAN}}
local COLORS = {red = "Red", yellow = "Yellow", blue = "Blue", purple = "Purple", green = "Green", cyan = "Cyan"}

-- Inside Resolve a script has no `io` (and maybe no `dofile`): files are read and written with Resolve's own
-- bmd.readfile / bmd.writefile, which hold one Lua table each (Fusion's .setting format).
local LOG = string.gsub(POINTER, "resolve%-latest%.setting$", "resolve-build.log")
local said = {}

local function say(msg)
  print("[EditKaro] " .. msg)
  said[#said + 1] = ((os and os.date) and os.date("%H:%M:%S ") or "") .. msg
  if bmd and bmd.writefile then pcall(bmd.writefile, LOG, {said = said}) end   -- the log, for when the Console is shut
end

local function read_table(path)
  if bmd and bmd.readfile then return bmd.readfile(path) end
  local f = io and io.open(path, "r")                    -- (plain Lua, outside Resolve)
  if not f then return nil end
  local text = f:read("*a")
  f:close()
  local chunk = (loadstring or load)("return " .. text)
  return chunk and chunk()
end

local function get_resolve()
  if resolve then return resolve end
  if Resolve then
    local ok, r = pcall(Resolve)
    if ok and r then return r end
  end
  for _, host in ipairs({fusion or false, fu or false, app or false}) do
    if host and host.GetResolve then
      local ok, r = pcall(host.GetResolve, host)
      if ok and r then return r end
    end
  end
  if bmd and bmd.scriptapp then
    local ok, r = pcall(bmd.scriptapp, "Resolve")
    if ok and r then return r end
  end
  return nil
end

local function load_plan(path)
  if not path and type(EMBEDDED_PLAN) == "table" then return EMBEDDED_PLAN, "the plan inside this script" end
  if not path then
    local ok, ptr = pcall(read_table, POINTER)
    if not ok or type(ptr) ~= "table" or not ptr.edit then
      return nil, "no export found (" .. POINTER .. ")"
    end
    path = ptr.edit
  end
  local ok, plan = pcall(read_table, path)
  if not ok or type(plan) ~= "table" then return nil, "could not read " .. path .. " (" .. tostring(plan) .. ")" end
  return plan, path
end

local function build(res, plan)
  local project = res:GetProjectManager():GetCurrentProject()
  if not project then
    say("open a project first (File > New Project), then run this again")
    return false
  end
  res:OpenPage("edit")
  project:SetSetting("timelineFrameRate", tostring(plan.fps_resolve))     -- only works before the first timeline
  project:SetSetting("timelineResolutionWidth", tostring(plan.width))
  project:SetSetting("timelineResolutionHeight", tostring(plan.height))
  local pool = project:GetMediaPool()
  local root = pool:GetRootFolder()
  local folder = pool:AddSubFolder(root, string.sub(plan.name, 1, 60)) or root
  pool:SetCurrentFolder(folder)
  say("project: " .. tostring(project:GetName()) .. "; media pool folder ready")

  local seen, paths = {}, {}
  for _, c in ipairs(plan.clips) do
    if not seen[c.path] then
      seen[c.path] = true
      paths[#paths + 1] = c.path
    end
  end
  table.sort(paths)
  local items = {}
  for _, p in ipairs(paths) do
    local got = pool:ImportMedia({p})
    if got and got[1] then items[p] = got[1] else say("could not import " .. p) end
  end

  say("imported " .. (function() local n = 0 for _ in pairs(items) do n = n + 1 end return n end)() .. " of " .. #paths .. " files")
  local timeline, name
  for n = 1, 29 do                                        -- built before: "<name> 2", "<name> 3" ...
    name = (n == 1) and plan.name or string.format("%s %d", plan.name, n)
    timeline = pool:CreateEmptyTimeline(name, "00:00:00:00") or pool:CreateEmptyTimeline(name)
    if timeline then break end
  end
  if not timeline then
    say('could not make a timeline called "' .. plan.name .. '"')
    return false
  end
  project:SetCurrentTimeline(timeline)
  say("timeline \"" .. name .. "\" made; placing clips ...")
  for _ = 1, 16 do
    if timeline:GetTrackCount("video") >= plan.video_tracks then break end
    timeline:AddTrack("video")
  end
  for _ = 1, 16 do
    if timeline:GetTrackCount("audio") >= plan.audio_tracks then break end
    timeline:AddTrack("audio", "stereo")
  end
  for k, n in ipairs(plan.video_names or {}) do timeline:SetTrackName("video", k, n) end
  for k, n in ipairs(plan.audio_names or {}) do timeline:SetTrackName("audio", k, n) end

  local clips = {}
  for i, c in ipairs(plan.clips) do clips[i] = c end
  table.sort(clips, function(a, b)                        -- pictures first, then by track, then in time
    local av, bv = a.track_kind == "video", b.track_kind == "video"
    if av ~= bv then return av end
    if a.track ~= b.track then return a.track < b.track end
    return a.record < b.record
  end)
  local end_fix, failed, zoomed = nil, {}, 0
  for _, c in ipairs(clips) do
    local mpi = items[c.path]
    if not mpi then
      failed[#failed + 1] = c.name
    else
      local info = {mediaPoolItem = mpi, startFrame = c.start, endFrame = c["end"] + (end_fix or 0),
                    trackIndex = c.track, recordFrame = c.record}
      if c.media_type then info.mediaType = c.media_type end
      local got = pool:AppendToTimeline({info})
      if not got or not got[1] then
        failed[#failed + 1] = c.name
      else
        if end_fix == nil and c.media_type ~= 2 then     -- is the end frame counted? measured on the first clip
          local dur = got[1]:GetDuration()
          end_fix = dur and (c.frames - dur) or 0
          if end_fix ~= 0 then
            timeline:DeleteClips(got)
            info.endFrame = c["end"] + end_fix
            got = pool:AppendToTimeline({info}) or {}
          end
        end
        for _, it in ipairs(got) do                       -- picture and sound come back; the zoom sticks to the picture
          if c.transform and it:SetProperties(c.transform) then zoomed = zoomed + 1 end
          if c.color then it:SetClipColor(c.color) end
        end
      end
    end
  end
  for _, m in ipairs(plan.markers or {}) do
    timeline:AddMarker(m.frame, COLORS[m.color] or "Red", m.name, m.note, math.max(1, m.duration))
  end
  say(string.format('built "%s": %d clips, %d zooms and boxes set, %d markers', name, #plan.clips - #failed, zoomed,
                    #(plan.markers or {})))
  if #failed > 0 then
    local first = {}
    for i = 1, math.min(12, #failed) do first[i] = failed[i] end
    say(string.format("not placed (%d): %s", #failed, table.concat(first, ", ")))
  end
  for _, n in ipairs(plan.by_hand or {}) do say("by hand: " .. n) end
  return true
end

local function main()
  say(string.format("started (%s; resolve %s, Resolve %s, fusion %s, app %s, bmd %s, io %s)", tostring(_VERSION),
                    type(resolve), type(Resolve), type(fusion), type(app), type(bmd), type(io)))
  local res = get_resolve()
  if not res then
    say("run this from inside DaVinci Resolve: Workspace > Scripts > EditKaro")
    return
  end
  local plan, where = load_plan(EDITKARO_PLAN)            -- (EDITKARO_PLAN: set by EditKaro's own tests)
  if not plan then
    say(where .. ": run  python run.py export <project>  first")
    return
  end
  say("building from " .. where .. " (" .. #plan.clips .. " clips)")
  local done = build(res, plan)
  if rawset and _G then rawset(_G, "EDITKARO_RESULT", done) end   -- (for EditKaro's own tests)
end

local ok, err = xpcall(main, debug and debug.traceback or function(e) return e end)
if not ok then say("ERROR: " .. tostring(err)) end
