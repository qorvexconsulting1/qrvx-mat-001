# Probe for rule R8: the natural Rego transliteration of the paper's
# provenance semantics (section 6.2), written the way the enforcement
# test's R8 text describes it. Provenance entries are recomputed from
# recorded grants and edges, so an entry for a delegate is defined
# from the delegator's entries: the entry rules are recursive, in
# exactly the shape the scope-level fixed point already failed in.
# This file exists to be compiled, and to record what the compiler
# says. It is never run for decisions.

package qrvxprov

valid(o) if {
	input.t >= o.valid_from
	expiry_ok(o)
	revoked_ok(o)
}

expiry_ok(o) if o.expiry == null

expiry_ok(o) if input.t < o.expiry

revoked_ok(o) if o.revoked_at == null

revoked_ok(o) if input.t < o.revoked_at

tags_ok(e, en) if {
	every tag in e.required_tags {
		tag in data.system.contexts[en.c]
	}
}

# Direct entries: a grant grounds an entry whose chain is the
# recipient alone.
ent[p] contains {"a": s.action, "r": s.resource, "c": s.context, "chain": [p]} if {
	p := data.system.principals[_]
	some g in data.system.grants
	g.principal == p
	valid(g)
	s := g.scopes[_]
}

# Delegated entries: the delegate's entry extends the delegator's.
ent[p] contains {"a": en.a, "r": en.r, "c": en.c, "chain": array.concat(en.chain, [p])} if {
	some e in data.system.edges
	p := e.delegate
	valid(e)
	en := ent[e.delegator][_]
	en.chain != null
	not p in en.chain
	{"action": en.a, "resource": en.r, "context": en.c} in e.scopes
	tags_ok(e, en)
}

# Ungrounded entries cross edges unchanged.
ent[p] contains en if {
	some e in data.system.edges
	p := e.delegate
	valid(e)
	en := ent[e.delegator][_]
	en.chain == null
	{"action": en.a, "resource": en.r, "context": en.c} in e.scopes
	tags_ok(e, en)
}
