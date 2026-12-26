--[[ EditKaro: build the edit in DaVinci Resolve with one click (0.10.2: Lua; 0.11.0: its own project).

`python run.py export <project>` (and `resolve <project>`) puts this script in Resolve's Scripts folder (Utility:
listed on every page) with the latest edit inside it. In Resolve: Workspace > Scripts > EditKaro.
It makes (or opens) a project named after your video and builds the edit there: your clips on V1/A1 with their zooms
(punch-ins) set in the Inspector, B-roll on V2 (side pictures in their box, purple cards where a picture is still
needed), text pop-ups on V3, the logo on V4, the music bed on A2, sound effects on A3, and every marker with its
colour, note and length. Two timelines: "v0 EditKaro - don't touch" (the edit as EditKaro made it) and "v1 my edit"
(the copy you work on). The Deliver page is set to save your export where EditKaro finds it. Nothing in any project
is deleted; files already in the project's media pool are used again. Workspace > Console shows what it did.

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

-- the log, for when the Console is shut: as plain text where this Resolve lets a script write (io), else Fusion's own
-- file format, also with / slashes (EK-020: Resolve 21.2.1 on Windows wrote none of the later builds' logs)
local function write_log()
  if io and io.open then
    local ok, done = pcall(function()
      local f = io.open(LOG, "wb")
      if not f then return false end
      f:write(table.concat(said, "\n") .. "\n")
      f:close()
      return true
    end)
    if ok and done then return end
  end
  if bmd and bmd.writefile then
    local ok, done = pcall(bmd.writefile, LOG, {said = said})
    if not (ok and done ~= false) then pcall(bmd.writefile, (string.gsub(LOG, "\\", "/")), {said = said}) end
  end
end

local function say(msg)
  print("[EditKaro] " .. msg)
  said[#said + 1] = ((os and os.date) and os.date("%H:%M:%S ") or "") .. msg
  write_log()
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

-- 1.1.0: only the objects in a list Resolve gives back (folders, clips): the owner's Resolve 21 on Windows puts a
-- plain number among a project's media pool folders, and the first build stopped there
local function objects(list)
  local out = {}
  if type(list) ~= "table" then return out end
  local keys = {}
  for k, v in pairs(list) do
    if type(v) == "userdata" or type(v) == "table" then keys[#keys + 1] = k end
  end
  table.sort(keys, function(a, b)                         -- in Resolve's order (1, 2, 3 ...), whatever the keys are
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

-- 0.11.0: the project named after the video: made the first time, opened again later; the open one if neither works
-- EK-020: the same name in other capitals is the same project. Windows says so too ("Lanka-Review" and
-- "lanka-review" can't both be there), but Resolve opens a project only by its exact name: the button could neither
-- make nor open it, and made "... 2" and "... 3" next to it
local function same_name(a, b)
  return a ~= nil and b ~= nil and string.lower(tostring(a)) == string.lower(tostring(b))
end

local function pick_project(pm, plan)
  local cur = pm:GetCurrentProject()
  local want = plan.project
  if not want then return cur end
  if cur and same_name(cur:GetName(), want) then
    say('building in the open project "' .. tostring(cur:GetName()) .. '"')
    return cur
  end
  pcall(function() pm:SaveProject() end)                  -- the project you had open keeps your work
  local ok, list = pcall(function() return pm:GetProjectListInCurrentFolder() end)
  if ok and type(list) == "table" then
    for _, name in pairs(list) do
      if type(name) == "string" and same_name(name, want) then
        local p = pm:LoadProject(name)
        if p then
          say('opened your project "' .. name .. '" (the new timelines go next to the old ones)')
          return p
        end
      end
    end
  end
  local p = pm:CreateProject(want)
  if p then
    say('made the project "' .. want .. '"')
    return p
  end
  p = pm:LoadProject(want)
  if p then
    say('opened the project "' .. want .. '" (made by an earlier click; the new timelines go next to the old ones)')
    return p
  end
  for n = 2, 9 do
    local name = string.format("%s %d", want, n)
    if cur and same_name(cur:GetName(), name) then return cur end    -- (made by an earlier click for the same reason)
    p = pm:CreateProject(name)
    if p then
      say('made the project "' .. name .. '"')
      return p
    end
  end
  say('could not make or open the project "' .. want .. '": building in the open project')
  return cur
end

local function norm(s)
  return string.lower(tostring(s or "")):gsub("[^%w]", "")
end

-- 0.14.0: a file's key: a Windows path (C:\... or \\server\...) the same with either slash and in any case, as
-- Windows treats it; others as they are
local function pathkey(p)
  p = tostring(p or "")
  if string.match(p, "^%a:[\\/]") or string.match(p, "^\\\\") then
    return string.lower((string.gsub(p, "\\", "/")))
  end
  return p
end

-- the clips already in a media pool folder, by their file: a second build imports nothing twice
local function clips_by_path(folder)
  local out = {}
  local ok, list = pcall(function() return folder:GetClipList() end)
  if not ok or type(list) ~= "table" then return out end
  for _, c in ipairs(objects(list)) do
    local ok2, p = pcall(function() return c:GetClipProperty("File Path") end)
    if ok2 and type(p) == "string" and p ~= "" then out[pathkey(p)] = c end
  end
  return out
end

local function folder_named(root, name)
  local ok, subs = pcall(function() return root:GetSubFolderList() end)
  if ok and type(subs) == "table" then
    for _, f in ipairs(objects(subs)) do
      local ok2, n = pcall(function() return f:GetName() end)
      if ok2 and n == name then return f end
    end
  end
  return nil
end

-- 2.1.0: the MP4's quality (Kb/s) on the Deliver page, from settings "export_kbps" (0 = leave it to Resolve). Resolve's
-- scripting asks for a number in "VideoQuality" (0 = automatic); a version that refuses is logged, never a stop.
-- EK-020: with an NVIDIA card, version 21 keeps its own "Rate Control" and "Bitrate", which no script setting reaches, and
-- it answers "done" all the same (the owner's export: 300 Mb/s where 80 were asked). A script can't read the quality back
-- either (21.2.1 has no GetRenderSettings). So: ask, read back where it can, and else say what to set and how to see it
local function set_quality(project, d, want)
  local kbps = tonumber(d.kbps) or 0
  if kbps <= 0 or want.then_mp4 then return end
  pcall(function() return project:SetRenderSettings({VideoQuality = kbps}) end)
  local ok, got = pcall(function() return project:GetRenderSettings() end)
  if ok and type(got) == "table" and tonumber(got.VideoQuality) == kbps then
    say("Deliver page quality: " .. kbps .. " Kb/s" .. (d.mp4_size and (" (" .. d.mp4_size .. ")") or ""))
    return
  end
  say("! CHECK THE QUALITY YOURSELF on the Deliver page: this Resolve lets no script set it for sure")
  say("!   Video > Rate Control: a variable or constant bitrate, then Bitrate: " .. kbps .. " Kb/s (older versions: Quality "
      .. "> Restrict to)")
  if d.mp4_size then
    say('!   "Estimated File Size" there should then be ' .. d.mp4_size .. "; much more = the bitrate is not set")
  end
end

-- 0.11.0: the Deliver page saves where EditKaro looks for your export (python run.py final), in the best format this
-- Resolve can make (an MP4 where it can; the free Resolve on Linux can't, so a format that fits on your disk)
local function set_deliver(project, d)
  if type(d) ~= "table" then return end
  local ok, formats = pcall(function() return project:GetRenderFormats() end)
  local have, lines = {}, {}
  if ok and type(formats) == "table" then
    for desc, ext in pairs(formats) do
      local ok2, codecs = pcall(function() return project:GetRenderCodecs(ext) end)
      local names = {}
      if ok2 and type(codecs) == "table" then
        for cdesc, cname in pairs(codecs) do
          names[#names + 1] = tostring(cdesc)
          have[ext] = have[ext] or {}
          have[ext][#have[ext] + 1] = {key = norm(cdesc) .. "|" .. norm(cname), name = cname, desc = tostring(cdesc)}
        end
        table.sort(names)
        table.sort(have[ext] or {}, function(a, b) return a.desc < b.desc end)
      end
      lines[#lines + 1] = tostring(desc) .. " (" .. tostring(ext) .. "): " .. table.concat(names, ", ")
    end
  end
  table.sort(lines)
  for _, ln in ipairs(lines) do say("this Resolve can save: " .. ln) end
  for _, want in ipairs(d.prefer or {}) do
    for _, c in ipairs(have[want.ext] or {}) do
      for _, needle in ipairs(want.codec or {}) do
        if string.find(c.key, needle, 1, true) and project:SetCurrentRenderFormatAndCodec(want.ext, c.name) then
          project:SetRenderSettings({SelectAllFrames = true, TargetDir = d.dir, CustomName = d.name})
          set_quality(project, d, want)
          say(string.format("Deliver page set: %s (%s, %s), saved as %s in %s", want.label, c.desc, want.size or "",
                            d.name, d.dir))
          if want.then_mp4 then
            say("(this Resolve makes no MP4: after your export,  python run.py final  turns it into the MP4 you upload)")
            if d.warning then say("! " .. d.warning) end
          end
          return true
        end
      end
    end
  end
  project:SetRenderSettings({TargetDir = d.dir, CustomName = d.name})
  say("Deliver page: the folder is set (" .. d.dir .. "); pick the format yourself")
  return false
end

local build
build = function(res, plan)
  local project = pick_project(res:GetProjectManager(), plan)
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
  local fname = string.sub(plan.name, 1, 60)
  local folder = folder_named(root, fname) or pool:AddSubFolder(root, fname) or root
  pool:SetCurrentFolder(folder)
  say("project: " .. tostring(project:GetName()) .. "; media pool folder ready")

  local seen, paths, runs = {}, {}, {}
  for _, c in ipairs(plan.clips) do
    if not seen[c.path] then
      seen[c.path] = true
      paths[#paths + 1] = c.path
    end
    if c.sequence then runs[c.path] = c.sequence end
  end
  table.sort(paths)
  local items, known, reused = {}, clips_by_path(folder), 0
  for _, p in ipairs(paths) do
    if known[pathkey(p)] then
      items[p] = known[pathkey(p)]
      reused = reused + 1
    else
      local got = {}
      local s = runs[p]
      if s then  -- 1.1.3: an effect: its numbered see-through PNG pictures, brought in as one clip
        got = objects(pool:ImportMedia({{FilePath = s.path, StartIndex = s.first, EndIndex = s.last}}))
      end
      if not got[1] then got = objects(pool:ImportMedia({p})) end   -- (else the same animation as a .mov)
      if got[1] then items[p] = got[1] else say("could not import " .. p) end
    end
  end

  say("imported " .. (function() local n = 0 for _ in pairs(items) do n = n + 1 end return n end)() .. " of " .. #paths
      .. " files" .. (reused > 0 and (" (" .. reused .. " already in the media pool)") or ""))
  local base = (plan.timelines and plan.timelines.base) or plan.name
  local timeline, name, nth
  for n = 1, 29 do                                        -- built before: "<name> (2)", "<name> (3)" ...
    name = (n == 1) and base or string.format("%s (%d)", base, n)
    timeline = pool:CreateEmptyTimeline(name, "00:00:00:00") or pool:CreateEmptyTimeline(name)
    nth = n
    if timeline then break end
  end
  if not timeline then
    say('could not make a timeline called "' .. base .. '"')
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
  -- 1.1.1: Resolve 21 gives back only the picture of a clip placed with its sound (the sound is linked to it)
  local function with_linked(got)
    local out, seen = {}, {}
    local function add(it)
      local ok, id = pcall(function() return it:GetUniqueId() end)
      local key = (ok and id) or it
      if not seen[key] then
        seen[key] = true
        out[#out + 1] = it
      end
    end
    for _, it in ipairs(got) do add(it) end
    for _, it in ipairs(got) do
      local ok, more = pcall(function() return it:GetLinkedItems() end)
      if ok then for _, m in ipairs(objects(more)) do add(m) end end
    end
    return out
  end
  -- 1.1.1: a clip Resolve placed longer or shorter than planned (a picture gets Resolve's still length, 5 s; a clip
  -- one frame short where the end frame isn't counted) is trimmed where it is, its sound with it (Resolve 21.2.1+)
  local function trim(it, c)
    local ok, done = pcall(function() return it:SetEnd(c.record + c.frames) end)
    local ok2, dur = pcall(function() return it:GetDuration() end)
    return ok and done and ok2 and dur == c.frames
  end
  local end_fix, failed, zoomed, links, leveled, to_level, long = nil, {}, 0, {}, 0, 0, {}
  local to_switch, switched = 0, 0
  for _, c in ipairs(clips) do if c.volume then to_level = to_level + 1 end end
  for _, c in ipairs(clips) do
    local mpi = items[c.path]
    if not mpi then
      failed[#failed + 1] = c.name
    else
      local info = {mediaPoolItem = mpi, startFrame = c.start, endFrame = c["end"] + (end_fix or 0),
                    trackIndex = c.track, recordFrame = c.record}
      if c.media_type then info.mediaType = c.media_type end
      local got = objects(pool:AppendToTimeline({info}))
      if not got[1] then
        failed[#failed + 1] = c.name
      else
        if end_fix == nil and c.media_type ~= 2 and not c.still then  -- is the end frame counted? the first clip
          local dur = got[1]:GetDuration()
          end_fix = dur and (c.frames - dur) or 0
          if end_fix ~= 0 and not trim(got[1], c) then  -- an older Resolve: out with its sound, and in again
            timeline:DeleteClips(with_linked(got))
            info.endFrame = c["end"] + end_fix
            local again = objects(pool:AppendToTimeline({info}))
            if not again[1] then                        -- its place still taken: as it was (a frame short at most)
              info.endFrame = c["end"]
              again = objects(pool:AppendToTimeline({info}))
            end
            if not again[1] then failed[#failed + 1] = c.name end
            got = again
          end
        elseif got[1]:GetDuration() ~= c.frames and not trim(got[1], c) and c.still then
          long[#long + 1] = c.name                      -- an older Resolve: the picture stays 5 s long
        end
        got = with_linked(got)
        for _, it in ipairs(got) do                       -- picture and sound come back; the zoom sticks to the picture
          if c.transform and it:SetProperties(c.transform) then zoomed = zoomed + 1 end
          if c.crop then                                  -- EK-029: two people side by side: each picture's sides cut off
            pcall(function() return it:SetProperties(c.crop) end)
          end
          if c.off then                                   -- EK-029: the camera not chosen: on its track, switched off
            to_switch = to_switch + 1
            local ok, done = pcall(function() return it:SetClipEnabled(false) end)
            if ok and done then switched = switched + 1 end
          end
          if c.color then it:SetClipColor(c.color) end
          if c.volume then                                -- 1.1.0: a take evened out with the next (the sound's volume)
            local ok, done = pcall(function() return it:SetProperties({AudioVolume = c.volume}) end)
            if ok and done then leveled = leveled + 1 end
          end
          if c.link then                                  -- 0.14.0: the picture and its cleaned voice, linked below
            links[c.link] = links[c.link] or {}
            links[c.link][#links[c.link] + 1] = it
          end
        end
      end
    end
  end
  -- 0.14.0: a picture and its cleaned voice (Resolve reads your original files, whose own sound is the noisy one) are
  -- linked, so they move and trim together like a clip with its own sound
  local n_links, linked = 0, 0
  for _, group in pairs(links) do
    if #group > 1 then
      n_links = n_links + 1
      local ok, done = pcall(function() return timeline:SetClipsLinked(group, true) end)
      if ok and done then linked = linked + 1 end
    end
  end
  if n_links > 0 then
    say(string.format("the voice track plays the cleaned voice: %d of %d clips linked to their picture%s", linked,
                      n_links, linked < n_links and " (select a picture and its voice, right-click > Link Clips)" or ""))
  end
  for _, n in ipairs(plan.audio_off or {}) do             -- EK-029: the second recording's own sound: there, not heard
    pcall(function() return timeline:SetTrackEnable("audio", n, false) end)
  end
  if to_switch > 0 then
    say(string.format("two recordings: %d clip(s) of the view that is not shown are switched off (select one and press D "
                      .. "to show it)%s", to_switch, switched >= to_switch and "" or
                      ": this Resolve could not switch all of them off from a script, press D on them yourself"))
  end
  if to_level > 0 then
    say(string.format("the voice evened out on %d clip(s) where one take is much louder than the next%s", to_level,
                      leveled >= to_level and "" or " (this Resolve took no volume from a script: set those clips' volume in the Inspector)"))
  end
  if #long > 0 then
    say(string.format("%d picture(s) kept Resolve's own length (this Resolve can't trim from a script): shorten them "
                      .. "to their marker by hand: %s", #long, table.concat(long, ", ", 1, math.min(12, #long))))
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
  local work, opened = plan.timelines and plan.timelines.work, timeline
  if work then                                            -- 0.11.0: you edit a copy; EditKaro's edit stays as it was
    local wname = (nth == 1) and work or string.format("%s (%d)", work, nth)
    local ok, copy = pcall(function() return timeline:DuplicateTimeline(wname) end)
    if ok and copy then
      project:SetCurrentTimeline(copy)
      opened = copy
      say('your working copy: "' .. wname .. '" (open now). "' .. name .. '" stays as EditKaro made it; '
          .. "before a big change, right-click your timeline in the media pool > Duplicate Timeline")
    else
      say('make your working copy yourself: right-click "' .. name .. '" in the media pool > Duplicate Timeline')
    end
  end
  for _, m in ipairs(plan.more or {}) do                  -- EK-027: the full version of a video made shorter, next to it
    local fine, why = pcall(build, res, m)
    if not fine then say("the full version could not be built (" .. tostring(why) .. ")") end
    project:SetCurrentTimeline(opened)                    -- your edit stays the one that is open
  end
  local ok, err = pcall(set_deliver, project, plan.deliver)
  if not ok then say("Deliver page not set (" .. tostring(err) .. "): pick the folder and format yourself") end
  pcall(function() res:GetProjectManager():SaveProject() end)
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
