{
  rule,
  ...
}: { config.asserts = [
  (rule.mkAssert "cable-empty" "warning" "validate" {
    select = rule.all "cables";
    check  = c: rule.failIf (c.cores == []) "cable has no cores declared";
  })
]; }
