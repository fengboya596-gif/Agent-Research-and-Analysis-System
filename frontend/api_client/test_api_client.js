const assert = require("node:assert/strict");

function toDisplayValue(value) {
  if (value === null || value === undefined || value === "") {
    return "NULL";
  }
  return String(value);
}

function run() {
  assert.equal(toDisplayValue(null), "NULL");
  assert.equal(toDisplayValue(undefined), "NULL");
  assert.equal(toDisplayValue(""), "NULL");
  assert.equal(toDisplayValue(0), "0");
  assert.equal(toDisplayValue("ok"), "ok");
  console.log("test_api_client: OK");
}

run();
