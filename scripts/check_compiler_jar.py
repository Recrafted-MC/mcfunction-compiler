#!/usr/bin/env python3
"""Inspect actual built JAR, not just source selection."""
import json, pathlib, sys, zipfile
root=pathlib.Path(__file__).resolve().parents[1]
fixture=sys.argv[1]=="fixture"
jars=[p for p in (root/"build/libs").glob("*.jar") if not p.name.endswith("-sources.jar")]
assert len(jars)==1,jars
with zipfile.ZipFile(jars[0]) as z:
    names=z.namelist()
    mod=json.loads(z.read("fabric.mod.json"))
    cfg=json.loads(z.read("function_compiler.mixins.json"))
    assert "plugin" not in cfg
    prefix="dev/functioncompiler/"
    for name in ("CompilerForkPlan024","CompilerForkExecutor025","CompilerForkBytecode025",
                 "IR036CostModel","TypedIREffectAnalysis","ScoreValueRevisionAccess","mixin/ScoreValueRevisionMixin"):
        assert prefix+name+".class" not in names,name
    for name in ("ReentrantQueueProbe","mixin/ScoreLifecycleFixtureMixin",
                 "mixin/ScoreboardQueueInjectionMixin","mixin/IntegrationMixinPlugin",
                 "IR048DispatchCensus","mixin/IR048BuildContextsFixtureMixin",
                 "mixin/IR048ContextChainFixtureMixin","mixin/IR048FunctionBuilderFixtureMixin",
                 "IR050SelectorCensus","mixin/IR050FunctionBuilderFixtureMixin",
                 "mixin/IR050EntitySelectorFixtureMixin","mixin/IR050PredicateFixtureMixin","mixin/IR050MacroFixtureMixin","mixin/IR051QueueFixtureMixin","IR052GuardWitness","mixin/IR052CallFunctionFixtureMixin",
                 "IR055Provenance","IR054PathWitness","mixin/IR054MacroPathFixtureMixin","mixin/IR054ProviderFixtureMixin","mixin/IR054AccessorFixtureMixin"):
        assert (prefix+name+".class" in names)==fixture,name
    assert ("function_compiler.fixtures.mixins.json" in names)==fixture
    assert ("function_compiler.fixtures.mixins.json" in mod["mixins"])==fixture
    assert ("-fixtures" in mod["version"])==fixture
    commands=z.read(prefix+"CompilerFixtures.class")
    for token in (b"fc_ir040_batch",b"fc_ir046_callback",b"fc_probe_leaf",b"fc_ir048_census",b"fc_ir048_callback",
                  b"FC_TYPED_IR048_BENCHMARK",b"context_native",b"context_typed",b"fc_ir050_census",b"fc_ir052_arm"):
        assert (token in commands)==fixture,token
print("INTEGRATION_JAR",json.dumps({"jar":jars[0].name,"fixture":fixture,"status":"accepted"}))
