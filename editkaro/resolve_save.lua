--[[ EditKaro: save your finished edit, so EditKaro learns from what you changed (1.7.0).

`python run.py export <project>` (and `resolve <project>`) puts this script next to the EditKaro button. In Resolve,
with your finished timeline open (usually "v1 my edit"): Workspace > Scripts > EditKaro save my edit. It reads that
timeline and "v0 EditKaro - don't touch" (the edit as EditKaro made it): every clip, where it sits, which part of its
file it plays, its zoom and box, its volume, the words of a title you typed, and the markers; and writes them into a
file EditKaro reads (`python run.py learn <project>`). It changes nothing in Resolve. Workspace > Console shows what it
did. Lua, like the button: every Resolve runs Lua scripts from its menu.
]]

local OUT_DIR = [==[{{SNAPSHOTS}}]==]
local BASE = [==[{{BASE}}]==]
local WORK = [==[{{WORK}}]==]
local SEP = string.find(OUT_DIR, "\\", 1, true) and "\\" or "/"
local said = {}

local function say(msg)
  print("[EditKaro] " .. msg)
  said[#said + 1] = msg
  if bmd and bmd.writefile then pcall(bmd.writefile, OUT_DIR .. SEP .. "save.log", {said = said}) end
end

-- only the objects in a list Resolve gives back (the owner's Resolve 21 on Windows puts a plain number among them)
local function objects(list)
  local out = {}
  if type(list) ~= "table" then return out end
  local keys = {}
  for k, v in pairs(list) do
    if type(v) == "userdata" or type(v) == "table" then keys[#keys + 1] = k end
  end
  table.sort(keys, function(a, b)
    if type(a) == type(b) and (type(a) == "number" or type(a) == "string") then return a < b end
    return type(a) == "number"
  end)
  for _, k in ipairs(keys) do out[#out + 1] = list[k] end
  return out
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

-- a method's answer, or nil when this Resolve has no such method (older versions miss some)
local spread = unpack or table.unpack
local function call(obj, method, ...)
  local args, n = {...}, select("#", ...)
  local ok, v = pcall(function() return obj[method](obj, spread(args, 1, n)) end)
  if ok then return v end
  return nil
end

local function scalars(t)
  local out = {}
  if type(t) ~= "table" then return out end
  for k, v in pairs(t) do
    local tv = type(v)
    if (tv == "number" or tv == "string" or tv == "boolean") and type(k) == "string" then out[k] = v end
  end
  return out
end

-- the words of a title typed in Resolve (Text+): a clip with no file
local function title_text(it)
  local n = call(it, "GetFusionCompCount")
  if type(n) ~= "number" or n < 1 then return nil end
  local comp = call(it, "GetFusionCompByIndex", 1)
  if not comp then return nil end
  local ok, tools = pcall(function() return comp:GetToolList(false, "TextPlus") end)
  if not ok or type(tools) ~= "table" then return nil end
  for _, tool in pairs(tools) do
    local ok2, s = pcall(function() return tool:GetInput("StyledText") end)
    if ok2 and type(s) == "string" and s ~= "" then return s end
  end
  return nil
end

local function dump(tl, role)
  local out = {name = call(tl, "GetName"), role = role, start = call(tl, "GetStartFrame"), ["end"] = call(tl, "GetEndFrame"),
               fps = call(tl, "GetSetting", "timelineFrameRate"), tracks = {}, markers = {}}
  local n_items = 0
  for _, kind in ipairs({"video", "audio"}) do
    local n = call(tl, "GetTrackCount", kind) or 0
    for i = 1, n do
      local track = {kind = kind, index = i, name = call(tl, "GetTrackName", kind, i),
                     enabled = call(tl, "GetIsTrackEnabled", kind, i), items = {}}
      for _, it in ipairs(objects(call(tl, "GetItemListInTrack", kind, i))) do
        local x = {name = call(it, "GetName"), start = call(it, "GetStart"), ["end"] = call(it, "GetEnd"),
                   duration = call(it, "GetDuration"), left = call(it, "GetLeftOffset"),
                   src_start = call(it, "GetSourceStartFrame"), src_end = call(it, "GetSourceEndFrame"),
                   color = call(it, "GetClipColor"), enabled = call(it, "GetClipEnabled")}
        local ok, props = pcall(function() return it:GetProperty() end)
        if ok then x.props = scalars(props) end
        local mpi = call(it, "GetMediaPoolItem")
        if mpi then
          x.path = call(mpi, "GetClipProperty", "File Path")
          x.fps = call(mpi, "GetClipProperty", "FPS")
        end
        if type(x.path) ~= "string" or x.path == "" then
          x.path = nil
          x.text = title_text(it)
        end
        track.items[#track.items + 1] = x
        n_items = n_items + 1
      end
      out.tracks[#out.tracks + 1] = track
    end
  end
  local ok, marks = pcall(function() return tl:GetMarkers() end)
  if ok and type(marks) == "table" then
    for frame, m in pairs(marks) do
      if type(m) == "table" then
        out.markers[#out.markers + 1] = {frame = tonumber(frame), color = m.color, name = m.name, note = m.note,
                                         duration = m.duration}
      end
    end
  end
  return out, n_items
end

local function starts(s, prefix)
  return type(s) == "string" and string.sub(s, 1, #prefix) == prefix
end

local function suffix(s, prefix)                          -- "v1 my edit (2)" -> " (2)"
  return starts(s, prefix) and string.sub(s, #prefix + 1) or nil
end

local function safe(name)
  return (string.gsub(tostring(name or "project"), "[^%w%-_%. ]", "_"))
end

local function main()
  local res = get_resolve()
  if not res then
    say("run this from inside DaVinci Resolve: Workspace > Scripts > EditKaro save my edit")
    return
  end
  local project = res:GetProjectManager():GetCurrentProject()
  if not project then
    say("open your video's project first, then run this again")
    return
  end
  local all = {}
  for i = 1, (call(project, "GetTimelineCount") or 0) do
    local tl = call(project, "GetTimelineByIndex", i)
    if tl then all[#all + 1] = tl end
  end
  local yours = call(project, "GetCurrentTimeline")
  if yours and starts(call(yours, "GetName"), BASE) then yours = nil end   -- EditKaro's own: not yours
  if not yours then                                       -- the newest working copy
    for i = #all, 1, -1 do
      if starts(call(all[i], "GetName"), WORK) then yours = all[i] break end
    end
  end
  if not yours then
    say('open your finished timeline (the one you exported), then run this again')
    return
  end
  local yname = call(yours, "GetName")
  local want = suffix(yname, WORK)                        -- its pair: the same "(2)" ...
  local base
  for i = #all, 1, -1 do
    local n = call(all[i], "GetName")
    if want and n == BASE .. want then base = all[i] break end
  end
  if not base then                                        -- ... else the newest EditKaro edit
    for i = #all, 1, -1 do
      if starts(call(all[i], "GetName"), BASE) then base = all[i] break end
    end
  end
  local snap = {editkaro = 1, kind = "snapshot", made = (os and os.date) and os.date("%Y-%m-%dT%H:%M:%S") or "",
                resolve = call(res, "GetVersionString"), project = call(project, "GetName"), timelines = {}}
  local mine, n1 = dump(yours, "v1")
  snap.timelines[#snap.timelines + 1] = mine
  local n0 = 0
  if base then
    local theirs
    theirs, n0 = dump(base, "v0")
    snap.timelines[#snap.timelines + 1] = theirs
  end
  local file = OUT_DIR .. SEP .. safe(snap.project) .. ".setting"
  local ok, err = false, "no way to write files in this Resolve"
  if bmd and bmd.writefile then
    local done, res2 = pcall(bmd.writefile, file, snap)
    ok, err = done and res2 ~= false, done and ("Resolve could not write " .. file) or res2
  end
  if not ok then
    say("could not save (" .. tostring(err) .. ")")
    return
  end
  say(string.format('saved your edit "%s" (%d clips)%s for EditKaro: %s', tostring(yname), n1,
                    base and string.format(' and "%s" (%d clips)', tostring(call(base, "GetName")), n0) or
                    ' (EditKaro\'s own timeline is not in this project: EditKaro compares with its plan)', file))
  say('nothing in Resolve changed. Next: tell Claude "learn from my edit" (python run.py learn <project>)')
  if rawset and _G then rawset(_G, "EDITKARO_RESULT", file) end   -- (for EditKaro's own tests)
end

local ok, err = xpcall(main, debug and debug.traceback or function(e) return e end)
if not ok then say("ERROR: " .. tostring(err)) end
