# Coding standards

Read at review time. Ruff, mypy and the test suite enforce the mechanical rules; these are the judgement calls they can't make.

## Match the nearest sibling

New code takes the shape of the closest existing code of the same kind. A new controller reads like the resource controllers (for example `src/controllers/bundles.py`): one decorated function per endpoint, `Annotated[..., Depends(...)]` parameters, explicit `HTTPException` details. A new service reads like the existing `*Service` classes, a new test like its neighbours. Repetition across resources is the house style.

Flag: routes registered in a loop, through `add_api_route`, or with synthesized signatures (`__signature__`).

## Behaviour lives on the type whose data it uses

A function whose inputs all come from one object (its fields, its model, its registry entry) is a method on that object.

Flag: a free function that takes one object as its first argument and reads only its attributes; a service helper that only chains two calls about the same object (a middle man).

## Precise types for known shapes

Annotate the narrowest type a value actually has, for example `dict[str, str | PydanticObjectId]` rather than `dict[str, Any]` when keys and value types are known. Name the type once it appears in three or more signatures. `Any` stays for genuinely open shapes, such as Mongo update pipelines and attribute maps.

When a result's type depends on which object or argument produced it, let the checker see that: a generic class whose type parameters are inferred from its constructor arguments (like the kinds in `src/domain/aliases.py`), or `@overload`s. Check a new generic API's inferred types with `reveal_type` under mypy. A `cast` is only for a runtime invariant the checker can't follow, and a comment names that invariant.

Flag: `Any` on a document, schema or id; a list or tuple of mixed domain objects the caller unpacks by position; a `cast` without a comment naming its invariant.
