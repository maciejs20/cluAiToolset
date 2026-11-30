-- stubs.lua: fake controller environment for running Object Manager generated Lua on a PC (Lua 5.3).
-- Load it first, create the technical objects the generated code uses, dofile() the generated script, call it,
-- then assert on H.calls, H.logs and H.vars. Example: tests/lua/test_harness_example.lua.
-- Generated code uses: setVar/getVar (user features), OBJ:get(i), OBJ:set(i, v), OBJ:execute(i, ...),
-- REMOTE:execute(0, "lua text") for another controller, clu.await(x) on Gate, logInfo/logWarning/logError.

local H = { calls = {}, logs = {}, vars = {}, passed = 0, failed = 0 }

-- H.reset(): clears recorded calls, logs and user features (objects keep their feature values)
function H.reset()
  H.calls = {}
  H.logs = {}
  H.vars = {}
end

local function record(text)
  H.calls[#H.calls + 1] = text
end

local function argsText(...)
  local parts = {}
  for i = 1, select("#", ...) do
    parts[#parts + 1] = tostring((select(i, ...)))
  end
  return table.concat(parts, ",")
end

-- H.object(name, features): global technical object; features maps feature index to value.
-- get returns the stored value (nil for an unknown index, as on the controller); set stores and records;
-- execute records "NAME:execute(i,args)" and returns nil.
function H.object(name, features)
  local o = { name = name, features = features or {} }
  function o:get(i)
    return self.features[i]
  end
  function o:set(i, v)
    record(self.name .. ":set(" .. argsText(i, v) .. ")")
    self.features[i] = v
  end
  function o:execute(i, ...)
    record(self.name .. ":execute(" .. argsText(i, ...) .. ")")
    return nil
  end
  rawset(_G, name, o)
  return o
end

-- H.remote(name, answer): proxy of another controller; execute(0, text) records "NAME<<text" and returns
-- answer(text) when answer is a function (simulates a remote read), otherwise nil
function H.remote(name, answer)
  local o = { name = name }
  function o:execute(_, text)
    record(self.name .. "<<" .. tostring(text))
    if type(answer) == "function" then
      return answer(text)
    end
    return nil
  end
  rawset(_G, name, o)
  return o
end

function setVar(n, v)
  H.vars[n] = v
end

function getVar(n)
  return H.vars[n]
end

function logInfo(m)
  H.logs[#H.logs + 1] = "INFO " .. tostring(m)
end

function logWarning(m)
  H.logs[#H.logs + 1] = "WARN " .. tostring(m)
end

function logError(m)
  H.logs[#H.logs + 1] = "ERROR " .. tostring(m)
end

clu = {}
function clu.await(v)
  return v
end

-- H.check(name, cond, detail): counts one assertion; prints FAIL with detail when cond is false
function H.check(name, cond, detail)
  if cond then
    H.passed = H.passed + 1
  else
    H.failed = H.failed + 1
    print("FAIL " .. name .. ": " .. tostring(detail))
  end
end

-- H.finish(): prints the summary line and exits 1 when an assertion failed
function H.finish()
  print("passed=" .. H.passed .. " failed=" .. H.failed)
  if H.failed > 0 then
    os.exit(1)
  end
end

return H
