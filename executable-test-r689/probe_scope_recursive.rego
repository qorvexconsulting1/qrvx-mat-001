# QRVX-MAT-001 semantics implemented in Rego, for the executable
# confirmation test (2026-12-13). This is a transliteration of the
# paper's reference evaluator (qrvx/model.py): effective authority is
# the least fixed point of
#
#   Eff(p) = ( Direct(p) union close(Derived(p)) ) - Denied(p)
#
# where Derived(p) collects incoming-edge contributions: under dynamic
# evaluation, the edge scope S intersected with the delegator's
# effective (post-deny) authority at time t; under snapshot evaluation,
# the edge's frozen scopes, stored on the edge record exactly as the
# reference model stores them (frozen_scopes, computed at creation).
# close is the identity under variant A (whole-atom) and the component
# recombination closure under variant B. Deny subtraction is applied
# per principal at every stage, as the paper's Definition 4 requires.
#
# Implementation note: the fixed point is expressed with recursive
# partial-object rules (eff / derived / closed). OPA rejects recursion
# that passes through functions, so no function appears on the
# recursive cycle; the acyclic helpers (valid, denied, tags_ok) may be
# functions.
#
# Inputs:
#   data.system  -- {contexts, principals, grants, edges, denies}
#                   scopes are {"action","resource","context"} objects;
#                   edges carry a "frozen" scope list for snapshot mode.
#   input        -- {principal, action, resource, context, t,
#                    variant: "A"|"B", mode: "dynamic"|"snapshot"}

package qrvx

# ---------------------------------------------------------------- validity

valid(o) if {
	input.t >= o.valid_from
	expiry_ok(o)
	revoked_ok(o)
}

expiry_ok(o) if o.expiry == null

expiry_ok(o) if input.t < o.expiry

revoked_ok(o) if o.revoked_at == null

revoked_ok(o) if input.t < o.revoked_at

# ---------------------------------------------------------------- denies

denied(p, s) if {
	some d in data.system.denies
	field_ok(d.principal, p)
	field_ok(d.action, s.action)
	field_ok(d.resource, s.resource)
	field_ok(d.context_name, s.context)
}

field_ok(pattern, _) if pattern == "*"

field_ok(pattern, value) if pattern == value

# ---------------------------------------------------------------- edge conditions

tags_ok(e, s) if {
	every tag in e.required_tags {
		tag in data.system.contexts[s.context]
	}
}

# ---------------------------------------------------------------- direct grants

direct[p] := scopes if {
	p := data.system.principals[_]
	scopes := {s |
		some g in data.system.grants
		g.principal == p
		valid(g)
		s := g.scopes[_]
	}
}

# ---------------------------------------------------------------- derived scopes

derived[p] contains s if {
	some e in data.system.edges
	p := e.delegate
	valid(e)
	input.mode == "dynamic"
	s := e.scopes[_]
	tags_ok(e, s)
	s in eff[e.delegator]
}

derived[p] contains s if {
	some e in data.system.edges
	p := e.delegate
	valid(e)
	input.mode == "snapshot"
	s := e.frozen[_]
}

# ---------------------------------------------------------------- composition closure

# Variant A: whole-atom, closure is the identity.
closed[p] contains s if {
	input.variant == "A"
	s := derived[p][_]
}

# Variant B: edge-derived scopes closed under component recombination.
closed[p] contains {"action": a, "resource": r, "context": c} if {
	input.variant == "B"
	some s1 in derived[p]
	a := s1.action
	some s2 in derived[p]
	r := s2.resource
	some s3 in derived[p]
	c := s3.context
}

# ---------------------------------------------------------------- fixed point

eff[p] contains s if {
	p := data.system.principals[_]
	s := direct[p][_]
	not denied(p, s)
}

eff[p] contains s if {
	p := data.system.principals[_]
	s := closed[p][_]
	not denied(p, s)
}

# ---------------------------------------------------------------- decision

default decision := {"allow": false, "reason": "atom not in effective authority"}

decision := {"allow": true, "reason": "atom in effective authority"} if {
	scope := {"action": input.action, "resource": input.resource, "context": input.context}
	scope in eff[input.principal]
}
