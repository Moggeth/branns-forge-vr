shader_type spatial;
// Brann's Forge VR - portal veil surface, "jewel window" rebuild. Drop-in for the previous portal_surface.gdshader:
// identical uniform names/types/defaults, same varyings, same storm/motif/signature functions (byte-identical).
// Mesh contract (node "Veil" in every <zone_id>.glb):
//   COLOR.r = 0 at the aperture rim, 1 at the centre (smoothstepped ring falloff)
//   UV      = aperture-space 0..1, Godot top-left orientation (UV.y = 0 at the top of the opening)
// Look: crisp graded destination in a darkened jewel throat, faceted gem bezel, two thin AA filaments with
// counter-running pulses, slow resonance lens ring. Unshaded alpha blend, no depth/screen reads, Mobile-safe.
render_mode blend_mix, depth_draw_never, cull_disabled, unshaded, fog_disabled;

uniform vec4 edge_color : source_color = vec4(0.94, 0.78, 0.42, 1.0);
uniform vec4 core_color : source_color = vec4(1.0, 0.95, 0.8, 1.0);
uniform vec4 deep_color : source_color = vec4(0.25, 0.14, 0.05, 1.0);
uniform float energy : hint_range(0.0, 3.0) = 1.0;      // overall brightness (0 = dormant)
uniform float opacity : hint_range(0.0, 1.0) = 0.82;
uniform float swirl_speed = 0.35;
uniform float swirl_twist = 2.2;
uniform float arms = 3.0;
uniform float time_offset = 0.0;                        // per-portal phase
uniform float swell : hint_range(0.0, 1.0) = 0.0;       // entrance swell: bulges toward the player and brightens
uniform float swell_bulge = 0.16;
uniform float release : hint_range(0.0, 1.0) = 0.0;     // exit release: 0->1 expanding ring, 1 = finished
uniform float lod_detail : hint_range(0.0, 1.0) = 1.0;  // 1 near (noise), 0 far (analytic only)
// --- new ---
uniform int theme : hint_range(0, 13) = 7;
// 0 pinewood_ruins 1 sandstone_quarry 2 enchanted_kitchen 3 mushroom_glade 4 crystal_hollow 5 sky_garden
// 6 ember_foundry 7 forge_yard 8 orchard_highlands 9 gloamfen 10 starfall_ridge 11 cloudbreak_keep
// 12 inventors_archive (museum: brass compass, jade light) 13 bellworks (bells, gears, gold/amber)
uniform sampler2D destination_view : source_color, filter_linear_mipmap, repeat_disable;
uniform float view_strength : hint_range(0.0, 1.0) = 0.78;   // how clearly the destination reads at the centre
uniform float parallax_depth : hint_range(0.0, 0.2) = 0.06;  // bounded parallax of the destination image (UV units)
uniform float refract_amount : hint_range(0.0, 0.05) = 0.018; // bounded field distortion of the destination
// --- storm (optional rim lightning; Sky Garden = theme 5, Cloudbreak Keep = theme 11 only) ---
uniform float storm_amount : hint_range(0.0, 1.0) = 0.0;   // 0 = byte-identical to reference; integration sets 1 on the two gates
uniform float storm_phase : hint_range(-1.0, 1.0) = -1.0;  // <0 = live (TIME + time_offset); 0..1 = frozen cycle phase for GPU tests

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}
float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash21(i), hash21(i + vec2(1, 0)), f.x), mix(hash21(i + vec2(0, 1)), hash21(i + vec2(1, 1)), f.x), f.y);
}

// ---------------- storm lightning ----------------
const float STORM_PERIOD = 4.0;   // seconds per charge/bloom/decay cycle (jittered to ~3.3-4.7 s apart)

// jagged rim offset in d-space for a given arc coordinate and bolt seed
float storm_jag(float s, float seed, float t) {
	return (vnoise(vec2(s * 7.0, seed)) - 0.5) * 0.075
	     + (vnoise(vec2(s * 23.0 + t * 0.35, seed + 7.1)) - 0.5) * 0.028;
}
// thin glowing line: sharp core + soft halo, distance in d units
float storm_line(float dist, float w) {
	return w / (abs(dist) + w) * smoothstep(w * 14.0, 0.0, abs(dist));
}
// returns rgb energy for the storm; a = polar angle (top of aperture = -PI/2), d = rim depth
vec3 storm_light(int th, float a, float d, float t, float vis) {
	// cycle + bounded per-event phase jitter
	float n;
	float f;
	if (storm_phase >= 0.0) {
		n = 0.0;
		f = clamp(storm_phase, 0.0, 1.0);
	} else {
		n = floor(t / STORM_PERIOD);
		float jit = (hash21(vec2(n, 3.7)) - 0.5) * 0.3;     // +-0.15 cycle -> events 3.4..4.6 s apart
		f = clamp(fract(t / STORM_PERIOD) - jit, 0.0, 1.0);
	}
	float seed = hash21(vec2(n, 11.3)) * 40.0;
	// envelope: slow charge (0..0.55), bloom (~0.62), decay (to 0.95), dormant tail
	float charge = smoothstep(0.05, 0.55, f);
	float env = smoothstep(0.35, 0.62, f) * (1.0 - smoothstep(0.66, 0.95, f));
	float glow_env = charge * (1.0 - smoothstep(0.7, 0.98, f));

	// arc placement: centred on the upper rim, swinging onto a side
	float centre = -1.5708 + (hash21(vec2(n, 5.9)) - 0.5) * 2.0;
	float span = 0.85 + hash21(vec2(n, 8.2)) * 0.35;
	float dir = hash21(vec2(n, 2.4)) > 0.5 ? 1.0 : -1.0;
	float da = a - centre;
	da -= 6.2832 * floor((da + 3.1416) / 6.2832);           // wrap to -PI..PI
	float u = da * dir / span * 0.5 + 0.5;                    // 0..1 along the bolt
	if (u < -0.2 || u > 1.2) return vec3(0.0);
	float in_arc = smoothstep(-0.02, 0.06, u) * smoothstep(1.02, 0.94, u);
	float head = smoothstep(0.12, 0.6, f) * 1.08;             // the filament travels as it charges
	float grown = smoothstep(head, head - 0.06, u);

	float base = 0.11 + 0.02 * sin(u * 3.1416);
	float main_d = base + storm_jag(da, seed, t);
	float w = 0.0035;
	float bolt = storm_line(d - main_d, w);

	// two forks peeling inward from the main filament
	float br = 0.0;
	for (int k = 0; k < 2; k++) {
		float fk = float(k);
		float uf = 0.28 + 0.38 * fk + (hash21(vec2(n, 20.0 + fk)) - 0.5) * 0.12;
		float bu = (u - uf) / (0.22 - 0.05 * fk);              // 0..1 along the branch
		if (bu > 0.0 && bu < 1.0) {
			float bd = storm_jag(da + uf * 9.0, seed + 3.0 + fk * 5.0, t) * 0.7
			         + main_d + bu * (0.07 + 0.03 * fk) + (vnoise(vec2(bu * 9.0, seed + fk)) - 0.5) * 0.02;
			float taper = 1.0 - bu;
			br += storm_line(d - bd, w * (0.4 + 0.6 * taper)) * taper * step(uf, head);
		}
	}

	// soft charging halo hugging the rim (never reaches the centre)
	float halo = exp(-pow((d - base) * 14.0, 2.0)) * in_arc;
	float shimmer = 0.85 + 0.15 * sin(t * 2.3 + u * 6.0);   // smooth, no strobing
	float filament = (bolt + br * 0.8) * in_arc * grown;

	vec3 hot;
	vec3 tint;
	if (th == 5) {          // sky garden: sky blue
		hot = vec3(0.86, 0.95, 1.0);
		tint = vec3(0.38, 0.72, 1.0);
	} else {                // cloudbreak keep: pale gold core, violet halo
		hot = vec3(1.0, 0.94, 0.76);
		tint = vec3(0.72, 0.55, 1.0);
	}
	vec3 c = hot * filament * (0.25 * charge + 1.6 * env) * shimmer
	       + mix(tint, hot, 0.25) * filament * 0.35 * glow_env
	       + tint * halo * (0.10 * glow_env + 0.30 * env);
	c *= smoothstep(0.42, 0.25, d);                           // keep the landscape clear in the centre
	return c * vis;
}

// ---------------- destination rim motifs (near tier only; centre d > 0.55 never touched) ----------------
float wrap_pi(float x) { return x - 6.2832 * floor((x + 3.1416) / 6.2832); }
vec3 motif(int th, vec2 p, float r, float a, float t, float d) {
	vec3 c = vec3(0.0);
	float an = a / 6.2832 + 0.5;
	float band = smoothstep(0.45, 0.04, d);
	if (th == 0) {        // pinewood: slanted canopy sun-shafts + rising sap glints
		float ray = smoothstep(0.6, 1.0, sin((p.x * 0.8 - p.y * 0.6) * 7.0 + sin(t * 0.21) * 0.8 + t * 0.12)) * (0.6 + 0.4 * sin(t * 0.37 + p.x * 2.0));
		vec2 q = vec2(p.x * 7.0, p.y * 7.0 + t * 0.45);
		float h = hash21(floor(q));
		float g = step(0.86, h) * smoothstep(0.28, 0.0, length(fract(q) - 0.5 - vec2(sin(t + h * 30.0) * 0.18, 0.0))) * (0.6 + 0.4 * sin(t * 2.0 + h * 40.0));
		c = (vec3(1.0, 0.82, 0.45) * ray * 0.45 + vec3(0.75, 1.0, 0.55) * g) * band;
	} else if (th == 1) { // quarry: chisel-cut square courses stepping outward + dust drifting along the floor
		float stp = floor(t * 0.6) + smoothstep(0.75, 1.0, fract(t * 0.6));
		float cut = fract(max(abs(p.x) * 1.15, abs(p.y)) * 5.0 - stp * 0.25);
		float flash = 0.6 + 0.8 * exp(-fract(t * 0.6 - 0.85) * 5.0);
		float line = smoothstep(0.07, 0.0, abs(cut - 0.5)) * flash;
		float dust = vnoise(vec2(p.x * 3.0 - t * 0.4, p.y * 4.0)) * smoothstep(0.2, 0.9, p.y);
		c = vec3(1.0, 0.84, 0.6) * (line * 0.5 + dust * 0.35) * band;
	} else if (th == 2) { // kitchen: steam ribbon curling up the sides + simmer bubbles on the sill
		float rib = exp(-pow((d - 0.17 - 0.05 * sin(p.y * 6.0 + t * 1.6)) * 28.0, 2.0));
		float puff = smoothstep(0.3, 0.9, 0.5 + 0.5 * sin(p.y * 5.0 + t * 1.4 + sin(a * 3.0)));
		vec2 q = vec2(p.x * 9.0, p.y * 9.0 + t * 0.9);
		float h = hash21(floor(q));
		float bub = step(0.8, h) * smoothstep(0.06, 0.0, abs(length(fract(q) - 0.5) - 0.12 - 0.12 * h)) * smoothstep(0.3, 0.9, p.y);
		c = (vec3(1.0, 0.94, 0.82) * rib * puff * 0.6 + vec3(1.0, 0.62, 0.36) * bub) * band;
	} else if (th == 3) { // mushroom: bioluminescent caps around the rim, pulse travelling round, ring exhalations
		float k = an * 14.0;
		float ci = floor(k);
		vec2 lp = vec2((fract(k) - 0.5) * 0.4, d - 0.11);
		float pulse = pow(0.5 + 0.5 * sin(t * 1.1 - ci * 0.9), 3.0);
		float rr = fract(t * 0.35 + hash21(vec2(ci, 3.0)));
		float dotv = smoothstep(0.05, 0.0, length(lp)) * (0.35 + pulse);
		float ring = exp(-pow((length(lp) - rr * 0.18) * 40.0, 2.0)) * (1.0 - rr) * pulse;
		c = mix(vec3(0.45, 1.0, 0.85), vec3(0.8, 0.55, 1.0), step(0.5, hash21(vec2(ci, 9.0)))) * (dotv + ring * 0.7);
	} else if (th == 4) { // crystal: prismatic radial facets with a specular glint sweeping round
		float k = (a + t * 0.05) * 7.0 / 6.2832;
		float fa = floor(k);
		float fr = fract(k);
		float edge = smoothstep(0.05, 0.0, min(fr, 1.0 - fr));
		float glint = exp(-pow(sin((a - t * 0.9) * 0.5), 2.0) * 60.0);
		vec3 hue = 0.55 + 0.45 * cos(6.2832 * (fa * 0.17 + vec3(0.0, 0.33, 0.67)));
		float fill = smoothstep(0.42, 0.1, d) * (0.3 + 0.7 * hash21(vec2(fa, 1.0)));
		c = mix(vec3(1.0), hue, 0.6) * (edge * 0.5 + glint * fill * 0.9) * band;
	} else if (th == 5) { // sky garden: soft wind streamers peeling off the rim (two layers)
		for (int L = 0; L < 2; L++) {
			float fl = float(L);
			float k = an * (5.0 - fl * 2.0) + t * (0.25 - fl * 0.08) + fl * 0.37;
			float s = fract(k);
			float h = hash21(vec2(floor(k), fl));
			float dc = 0.03 + (0.16 + 0.12 * h) * s * s + 0.012 * sin(s * 9.0 + t * 2.0 + h * 6.0);
			float w = 0.01 + 0.035 * s;
			float taper = smoothstep(0.0, 0.2, s) * (1.0 - smoothstep(0.55, 1.0, s));
			c += vec3(0.92, 0.97, 1.0) * exp(-pow((d - dc) / w, 2.0)) * taper * (0.75 - fl * 0.3);
		}
	} else if (th == 6) { // ember foundry: sparks spiralling up through kiln heat + glowing kiln mouth
		for (int L = 0; L < 2; L++) {
			float fl = float(L);
			float sc = 6.0 + 2.0 * fl;
			vec2 q = vec2(p.x * sc, p.y * sc + t * (1.8 + 0.6 * fl));
			float h = hash21(floor(q) + fl * 17.0);
			vec2 lp = fract(q) - 0.5;
			lp.x += sin(t * 3.2 + h * 6.28 + q.y * 1.4) * 0.28;
			lp *= vec2(9.0, 3.5);
			float spark = step(0.78, h) * exp(-dot(lp, lp)) * (0.6 + 0.4 * sin(t * 9.0 + h * 50.0));
			c += mix(vec3(1.0, 0.45, 0.1), vec3(1.0, 0.92, 0.65), h) * spark;
		}
		c *= band * mix(0.5, 1.0, smoothstep(-0.5, 0.8, p.y));
		c += vec3(1.0, 0.35, 0.08) * 0.45 * smoothstep(0.3, 0.0, d) * smoothstep(0.2, 1.0, p.y) * (0.7 + 0.3 * sin(t * 1.3));
	} else if (th == 7) { // forge yard: hammered-gold tick ring turning slowly + hearth breath
		float k = (a + t * 0.12) * 24.0 / 6.2832;
		float major = step(0.5, fract(floor(k) / 6.0 + 0.01)) * 0.0 + step(fract(floor(k) / 6.0), 0.01);
		float tick = smoothstep(0.12, 0.0, abs(fract(k) - 0.5) - 0.06) * smoothstep(0.06, 0.08, d) * smoothstep(0.15 + major * 0.05, 0.13 + major * 0.05, d);
		c = vec3(1.0, 0.8, 0.42) * (tick * (0.5 + 0.3 * sin(t * 0.8)) + 0.25 * smoothstep(0.25, 0.0, d) * (0.5 + 0.5 * sin(t * 0.9)));
	} else if (th == 8) { // orchard: blossom petals tumbling diagonally across the rim
		vec2 q = vec2(p.x * 5.0 + t * 0.35, p.y * 5.0 - t * 0.6);
		float h = hash21(floor(q));
		vec2 lp = fract(q) - 0.5 - (vec2(h, fract(h * 7.0)) - 0.5) * 0.3;
		float ra = t * 1.5 + h * 6.0;
		lp = mat2(vec2(cos(ra), sin(ra)), vec2(-sin(ra), cos(ra))) * lp;
		lp.x /= 0.3 + 0.7 * abs(sin(t * 2.0 + h * 9.0));
		float petal = step(0.72, h) * smoothstep(0.03, 0.0, length(lp * vec2(1.0, 2.3)) - 0.16);
		c = mix(vec3(1.0, 0.74, 0.82), vec3(0.7, 0.95, 0.5), step(0.92, h)) * petal * band;
	} else if (th == 9) { // gloamfen: three will-o-wisps gliding round the rim with tails + low mist
		for (int i = 0; i < 3; i++) {
			float fi = float(i);
			float ang = t * (0.18 + 0.05 * fi) + fi * 2.1;
			float x = wrap_pi(a - ang);
			float dd = d - (0.16 + 0.05 * sin(t * 0.7 + fi));
			float blink = smoothstep(0.2, 0.9, 0.5 + 0.5 * sin(t * 1.7 + fi * 2.3));
			float head = exp(-(x * x * 40.0 + dd * dd * 300.0));
			float tail = exp(-dd * dd * 600.0) * step(x, 0.0) * exp(x * 3.0) * 0.4;
			c += vec3(0.55, 1.0, 0.75) * (head + tail) * blink;
		}
		c += vec3(0.5, 0.75, 0.7) * 0.25 * (0.5 + 0.5 * sin(p.x * 3.0 - t * 0.3 + sin(p.y * 5.0 + t * 0.2))) * smoothstep(0.35, 0.95, p.y) * band;
	} else if (th == 10) { // starfall: twinkling rim stars + one shooting star per ~3.2 s along the rim
		vec2 q = mat2(vec2(cos(t * 0.03), sin(t * 0.03)), vec2(-sin(t * 0.03), cos(t * 0.03))) * p * 9.0;
		float h = hash21(floor(q));
		vec2 lp = fract(q) - 0.5;
		float star = step(0.88, h) * (smoothstep(0.05, 0.0, abs(lp.x)) * smoothstep(0.3, 0.0, abs(lp.y)) + smoothstep(0.05, 0.0, abs(lp.y)) * smoothstep(0.3, 0.0, abs(lp.x)));
		star *= 0.4 + 0.6 * pow(0.5 + 0.5 * sin(t * 2.5 + h * 60.0), 3.0);
		float n = floor(t / 3.2);
		float f = fract(t / 3.2);
		float x = wrap_pi(a - (hash21(vec2(n, 4.0)) * 6.2832 + f * 2.8));
		float dd = d - 0.14;
		float shoot = (exp(-dd * dd * 2500.0) * step(x, 0.0) * exp(x * 6.0) + exp(-(x * x * 400.0 + dd * dd * 800.0))) * smoothstep(0.0, 0.05, f) * (1.0 - smoothstep(0.4, 0.5, f));
		c = vec3(0.8, 0.86, 1.0) * star * band + vec3(1.0, 0.95, 0.85) * shoot;
	} else if (th == 11) { // cloudbreak: billows rolling along the rim + gold sun-breaks fanning from the top
		float bil = smoothstep(0.45, 0.8, 0.5 + 0.5 * sin(an * 6.2832 * 4.0 - t * 0.6 + sin(d * 12.0 - t * 0.8) * 0.8)) * smoothstep(0.3, 0.05, d);
		float rays = pow(0.5 + 0.5 * sin(a * 9.0 + sin(t * 0.3) * 0.5), 6.0) * smoothstep(0.5, 0.1, d) * smoothstep(0.2, -0.6, p.y) * (0.5 + 0.5 * sin(t * 0.45));
		c = vec3(0.9, 0.88, 1.0) * bil * 0.45 + vec3(1.0, 0.85, 0.5) * rays * 0.5;
	} else if (th == 12) { // inventor's archive: engraved brass compass dial + jade needle settling each 6 s
		float k = a * 36.0 / 6.2832;
		float major = step(fract(floor(k) / 9.0), 0.01);
		float tick = smoothstep(0.1, 0.0, abs(fract(k) - 0.5) - 0.05) * smoothstep(0.045, 0.06, d) * smoothstep(0.11 + major * 0.04, 0.09 + major * 0.04, d);
		float k8 = a * 8.0 / 6.2832 + 0.5;
		float fr8 = fract(k8) - 0.5;
		float len = mod(floor(k8), 2.0) < 0.5 ? 0.26 : 0.2;
		float along = (d - 0.1) / (len - 0.1);
		float hw = 0.32 * (1.0 - along);
		float tri = step(0.0, along) * step(along, 1.0) * smoothstep(hw, hw - 0.04, abs(fr8));
		float face = fr8 > 0.0 ? 1.0 : 0.5;
		float f = fract(t / 6.0);
		float na = -1.5708 + floor(t / 6.0) * 0.785 + 0.9 * exp(-f * 4.0) * sin(f * 48.0);
		float dn = wrap_pi(a - na);
		float beam = exp(-dn * dn * 120.0) * smoothstep(0.42, 0.08, d);
		c = vec3(0.95, 0.75, 0.4) * (tick * 0.6 + tri * face * 0.35) + vec3(0.45, 1.0, 0.7) * beam * 0.8;
	} else {               // 13 bellworks: escapement-ticked gear ring + golden chime ripples from the crown
		float ta = (floor(t * 1.2) + smoothstep(0.0, 0.25, fract(t * 1.2))) * 6.2832 / 40.0;
		float fr = fract((a + ta) * 20.0 / 6.2832);
		float tooth = smoothstep(0.3, 0.36, fr) * smoothstep(0.8, 0.74, fr);
		float gear = smoothstep(0.08, 0.09, d) * smoothstep(0.13, 0.12, d) + tooth * smoothstep(0.04, 0.05, d) * smoothstep(0.09, 0.08, d);
		float f = fract(t / 2.4);
		float rd = length(p - vec2(0.0, -0.92));
		float ripple = exp(-pow((rd - f * 1.1) * 18.0, 2.0)) * pow(1.0 - f, 1.5) * band;
		c = vec3(1.0, 0.78, 0.38) * gear * 0.6 + vec3(1.0, 0.62, 0.22) * ripple * 0.8;
	}
	return c;
}

varying float v_depth;
varying vec3 v_view_obj;

void vertex() {
	v_depth = COLOR.r;
	VERTEX.z += swell * swell_bulge * smoothstep(0.0, 1.0, COLOR.r);
	// camera position in object space -> view direction for parallax
	vec3 cam_obj = (inverse(MODEL_MATRIX) * vec4(INV_VIEW_MATRIX[3].xyz, 1.0)).xyz;
	v_view_obj = VERTEX - cam_obj;
}

// Per-theme moving signature. Returns pattern 0..1; p = centred aperture coords (y down), r, a polar.
float signature(int th, vec2 p, float r, float a, float t, float d) {
	float s = 0.5;
	if (th == 0) {        // pinewood: slow rising sap-motes and drifting needle bands
		s = 0.5 + 0.5 * sin(p.x * 9.0 + sin(p.y * 3.0 + t * 0.6) * 1.5) * 0.6 + 0.4 * smoothstep(0.85, 1.0, sin(p.y * 6.0 + t * 0.9 + p.x * 2.0));
	} else if (th == 1) { // quarry: horizontal strata sliding in steps, survey hairlines
		float strata = fract(p.y * 3.0 + floor(t * 0.5) * 0.12 + smoothstep(0.0, 1.0, fract(t * 0.5)) * 0.12);
		s = smoothstep(0.0, 0.1, strata) * (1.0 - smoothstep(0.85, 1.0, strata)) * 0.7 + 0.3 * step(0.985, cos(p.x * 6.2832));
	} else if (th == 2) { // kitchen: rising steam curls, warm convection
		vec2 q = vec2(p.x * 3.0 + sin(p.y * 4.0 + t) * 0.4, p.y * 2.0 + t * 0.8);
		s = 0.5 + 0.5 * sin(q.x * 2.0 + sin(q.y * 3.0) * 2.0);
	} else if (th == 3) { // mushroom: slow breathing spore rings radiating outward
		s = 0.5 + 0.5 * sin(r * 14.0 - t * 1.2 + sin(a * 5.0) * 0.6);
		s *= 0.6 + 0.4 * sin(t * 0.7 + a * 2.0);
	} else if (th == 4) { // crystal: faceted prismatic shards, slowly rotating facets
		float fa = floor((a + t * 0.15) * 6.0 / 6.2832);
		s = 0.35 + 0.65 * fract(sin(fa * 12.9898) * 43758.5) * (0.5 + 0.5 * sin(r * 8.0 - t * 1.4 + fa));
	} else if (th == 5) { // sky garden: soft cloud-drift lanes blowing sideways
		s = 0.5 + 0.5 * sin(p.y * 5.0 + sin(p.x * 2.0 - t * 0.9) * 1.6 - t * 0.3);
		s = mix(s, 1.0, 0.25);
	} else if (th == 6) { // ember foundry: upward heat shimmer with ember sparks
		float shimmer = 0.5 + 0.5 * sin(p.y * 10.0 + t * 3.0 + sin(p.x * 7.0) * 1.5);
		vec2 cell = vec2(p.x * 6.0, p.y * 6.0 + t * 1.6);
		float spark = step(0.93, hash21(floor(cell))) * smoothstep(0.35, 0.0, length(fract(cell) - 0.5));
		s = shimmer * 0.7 + spark;
	} else if (th == 7) { // forge yard (home): steady inward hearth spiral, the classic signature
		float tw = a + swirl_twist * (1.0 - r) + t * swirl_speed * 2.0;
		s = 0.5 + 0.5 * sin(tw * arms + r * 7.0 + t * swirl_speed * 6.0);
	} else if (th == 8) { // orchard: dappled leaf-light, gentle sway
		vec2 q = p * 4.0 + vec2(sin(t * 0.5) * 0.6, cos(t * 0.4) * 0.3);
		s = smoothstep(0.3, 0.8, 0.5 + 0.25 * (sin(q.x * 1.7 + q.y) + sin(q.y * 2.3 - q.x * 0.7 + t * 0.6)));
	} else if (th == 9) { // gloamfen: low mist ripples spreading from drifting wisps
		vec2 c1 = vec2(sin(t * 0.3) * 0.4, 0.3 + cos(t * 0.23) * 0.2);
		s = 0.5 + 0.5 * sin(length(p - c1) * 16.0 - t * 1.5) * smoothstep(1.2, 0.0, length(p - c1));
		s = mix(s, 0.5 + 0.5 * sin(p.y * 3.0 + t * 0.4), 0.4);
	} else if (th == 10) { // starfall: rotating star field with streaks across
		vec2 q = mat2(vec2(cos(t * 0.05), sin(t * 0.05)), vec2(-sin(t * 0.05), cos(t * 0.05))) * p * 7.0;
		float star = step(0.9, hash21(floor(q))) * smoothstep(0.3, 0.0, length(fract(q) - 0.5));
		float streak = smoothstep(0.03, 0.0, abs(fract(p.x * 0.5 + p.y * 0.8 - t * 0.25) - 0.5) - 0.01) * smoothstep(1.0, 0.2, r);
		s = 0.25 + star * 1.2 + streak * 0.5;
	} else if (th == 12) { // inventor's archive: slow compass-rose sweep
		s = 0.5 + 0.5 * sin(a * 4.0 + sin(t * 0.5) * 0.6 + r * 6.0);
	} else if (th == 13) { // bellworks: gear lobes advancing on an escapement tick
		s = 0.5 + 0.5 * sin((a + (floor(t) + smoothstep(0.0, 0.3, fract(t))) * 0.157) * 10.0 + r * 5.0);
	} else {               // cloudbreak keep: banner-like vertical wind waves, bright breaks
		float wave = sin(p.x * 3.0 + sin(p.y * 2.0 + t * 1.1) * 1.2 - t * 0.8);
		s = 0.5 + 0.5 * wave;
		s = mix(s, 1.0, smoothstep(0.7, 1.0, sin(p.y * 1.5 - t * 0.35)) * 0.4);
	}
	return clamp(s, 0.0, 1.5);
}

// ---------------- jewel palette (art-directed per destination; edge/deep uniforms blended in lightly) ----------------
// deep = throat/crevice tone, gem = saturated body colour, hot = thin filament colour (never pure white)
void palette(int th, out vec3 deep, out vec3 gem, out vec3 hot) {
	if (th == 0)       { deep = vec3(0.015, 0.075, 0.040); gem = vec3(0.16, 0.60, 0.28); hot = vec3(1.00, 0.84, 0.48); } // pinewood: emerald + canopy gold
	else if (th == 1)  { deep = vec3(0.120, 0.040, 0.012); gem = vec3(0.92, 0.46, 0.12); hot = vec3(1.00, 0.86, 0.58); } // quarry: fire amber
	else if (th == 2)  { deep = vec3(0.120, 0.020, 0.030); gem = vec3(0.88, 0.30, 0.20); hot = vec3(1.00, 0.82, 0.62); } // kitchen: garnet + copper
	else if (th == 3)  { deep = vec3(0.060, 0.015, 0.120); gem = vec3(0.52, 0.26, 0.92); hot = vec3(0.56, 1.00, 0.86); } // mushroom: amethyst + biolume
	else if (th == 4)  { deep = vec3(0.005, 0.050, 0.110); gem = vec3(0.10, 0.66, 0.88); hot = vec3(0.82, 0.96, 1.00); } // crystal: aquamarine
	else if (th == 5)  { deep = vec3(0.012, 0.050, 0.160); gem = vec3(0.24, 0.58, 1.00); hot = vec3(0.88, 0.95, 1.00); } // sky: sapphire
	else if (th == 6)  { deep = vec3(0.140, 0.020, 0.004); gem = vec3(1.00, 0.30, 0.04); hot = vec3(1.00, 0.78, 0.40); } // ember: carnelian
	else if (th == 7)  { deep = vec3(0.100, 0.040, 0.010); gem = vec3(0.94, 0.58, 0.18); hot = vec3(1.00, 0.88, 0.60); } // forge yard: hearth gold
	else if (th == 8)  { deep = vec3(0.060, 0.030, 0.030); gem = vec3(0.92, 0.46, 0.50); hot = vec3(1.00, 0.88, 0.72); } // orchard: rose quartz
	else if (th == 9)  { deep = vec3(0.000, 0.060, 0.045); gem = vec3(0.12, 0.70, 0.46); hot = vec3(0.70, 1.00, 0.78); } // gloamfen: fen jade
	else if (th == 10) { deep = vec3(0.015, 0.020, 0.120); gem = vec3(0.32, 0.40, 1.00); hot = vec3(0.88, 0.90, 1.00); } // starfall: lapis
	else if (th == 11) { deep = vec3(0.050, 0.030, 0.140); gem = vec3(0.58, 0.46, 1.00); hot = vec3(1.00, 0.90, 0.70); } // cloudbreak: iolite + sun
	else if (th == 12) { deep = vec3(0.005, 0.060, 0.045); gem = vec3(0.08, 0.66, 0.48); hot = vec3(1.00, 0.80, 0.44); } // archive: jade + brass
	else               { deep = vec3(0.110, 0.045, 0.000); gem = vec3(0.98, 0.62, 0.14); hot = vec3(1.00, 0.90, 0.66); } // bellworks: bell gold
}

// anti-aliased thin line in d-space (fwidth keeps it 1-2 px crisp at any distance; no shimmer in VR)
float thin_line(float dist, float w, float aa) {
	return 1.0 - smoothstep(w, w + aa * 1.5, abs(dist));
}

void fragment() {
	float t = TIME + time_offset;
	vec2 p = (UV - vec2(0.5)) * 2.0;
	float r = length(p);
	float a = atan(p.y, p.x);
	float d = clamp(v_depth, 0.0, 1.0);
	bool front = FRONT_FACING;
	bool hi = lod_detail > 0.5;
	float en = clamp(energy, 0.0, 1.0);
	float flare = clamp(energy - 1.0, 0.0, 2.0);          // entrance/exit flash: soft-compressed, never a flashbang
	float awake = smoothstep(0.2, 0.95, energy);          // 0.25 dormant -> ~0.03

	vec3 deep;
	vec3 gem;
	vec3 hot;
	palette(theme, deep, gem, hot);
	hot = mix(hot, core_color.rgb, 0.12);
	vec3 ec = edge_color.rgb;
	float eg = dot(ec, vec3(0.3333));
	gem = mix(gem, clamp(vec3(eg) + (ec - vec3(eg)) * 1.7, 0.0, 1.0), 0.15);
	deep = mix(deep, deep_color.rgb * 0.45, 0.15);

	float sig = signature(theme, p, r, a, t, d);
	float grain = 0.5;
	if (hi) {
		grain = vnoise(p * 3.0 + vec2(t * 0.15, -t * 0.2)) * 0.65 + vnoise(p * 7.0 - vec2(0.0, t * 0.3)) * 0.35;
	}
	float pattern = mix(sig, grain, 0.25 * lod_detail);

	// ---- window weights from the veil falloff (follows the aperture shape: no rectangle)
	float aa = max(fwidth(d), 0.0008);
	float win = smoothstep(0.13, 0.40, d);                // destination fully owns the centre
	float bezel_m = smoothstep(0.02, 0.05, d) * (1.0 - smoothstep(0.13, 0.20, d));

	// ---- destination: bounded parallax, calm centre, rim-weighted refraction, resonance lens ripple
	vec3 vd = normalize(v_view_obj);
	vec2 par = clamp(vd.xy / max(abs(vd.z), 0.35), vec2(-1.0), vec2(1.0)) * parallax_depth * vec2(1.0, -1.0);
	vec2 refr = (vec2(grain, sig) - 0.5) * refract_amount * (1.0 - 0.85 * win) * lod_detail;
	if (hi && (theme == 6 || theme == 5)) {               // kiln heat haze rising / sideways wind ripple, rim-weighted, bounded
		float hz = smoothstep(0.6, 0.15, d);
		refr += (theme == 6 ? vec2(sin(p.y * 22.0 + t * 5.0 + sin(p.x * 9.0) * 1.5), 0.0) : vec2(0.0, sin(p.x * 9.0 - t * 2.2))) * refract_amount * 0.6 * hz;
	}
	float rp = fract(t * 0.14 + float(theme) * 0.071);    // resonance: one slow lens ring drifting inward every ~7 s
	float res = exp(-pow((d - mix(0.1, 1.05, rp)) * 9.0, 2.0)) * sin(rp * 3.1416);
	refr += (p / max(r, 0.001)) * res * 0.0045 * lod_detail;
	vec2 duv = UV + par * (front ? 1.0 : -1.0) + refr;
	duv = mix(vec2(0.5), duv, 0.90 - 0.035 * swell);      // zoom hides parallax edges; swell leans you in
	if (!front) duv.x = 1.0 - duv.x;                     // rear: view mirrors as if seen through
	duv = clamp(duv, vec2(0.002), vec2(0.998));
	vec3 dest = texture(destination_view, duv).rgb;
	if (hi) {                                             // unsharp mask: crisp read at 4 m without aliasing
		vec3 soft = texture(destination_view, duv, 2.0).rgb;
		dest = max(dest + (dest - soft) * 0.6, vec3(0.0));
	}
	// fallback: no destination bound (default 1-4 px texture) -> procedural jewel vortex instead of a white card
	ivec2 vsz = textureSize(destination_view, 0);
	if (vsz.x < 8) {
		float tw = a + swirl_twist * (1.0 - r) + t * swirl_speed;
		float sw = 0.5 + 0.5 * sin(tw * arms + r * 6.0);
		dest = mix(deep * 1.6, gem * 0.8, sw * 0.6 * smoothstep(1.1, 0.1, r)) + hot * pow(sw, 6.0) * 0.18;
	}
	// grade: richer saturation + gentle contrast, shadows pick up the gem tone (jewel depth, not grey haze)
	float lum = dot(dest, vec3(0.2126, 0.7152, 0.0722));
	dest = mix(vec3(lum), dest, 1.24);
	dest = clamp((dest - 0.5) * 1.10 + 0.5 - 0.02, 0.0, 1.0);
	dest = mix(dest, dest * 0.75 + gem * 0.25 * (0.35 + lum), 0.22 * (1.0 - lum));
	// throat: the view recedes into a darkened jewel aperture toward the rim
	float throat = smoothstep(0.12, 0.62, d);
	dest *= mix(0.38, 1.0, throat);
	dest = mix(dest, deep * 1.4 + gem * 0.12, (1.0 - throat) * 0.35);
	// glass: one faint slow sheen band, tinted, view-dependent (reads as a pane, never a white glare)
	float sheen = smoothstep(0.93, 1.0, sin((p.x * 0.75 - p.y * 0.65) * 2.4 + vd.x * 1.5 + t * 0.12));
	dest += hot * sheen * 0.045 * win * lod_detail;

	// ---- faceted gem bezel with flowing caustics
	float an = a / 6.2832 + 0.5;
	float fid = floor(an * 32.0);
	float facet = hash21(vec2(fid, float(theme) + 1.0));
	float toplit = 0.5 - 0.5 * p.y;                        // p.y is down: crown catches more light
	vec3 bezel = mix(deep * 1.2, gem * 0.9, 0.25 + 0.45 * pattern) * (0.7 + 0.35 * facet) * (0.8 + 0.3 * toplit);
	float fedge = smoothstep(0.06, 0.0, min(fract(an * 32.0), 1.0 - fract(an * 32.0)));
	bezel *= 1.0 - 0.35 * fedge;                          // crevices between facets
	if (hi) {
		float ca = vnoise(vec2(an * 40.0 + t * 0.25, d * 14.0 - t * 0.6));
		bezel += mix(gem, hot, 0.4) * pow(ca, 3.0) * 0.55;
	}

	// ---- thin luminous rim energies: outer filament with two counter-running pulses, inner breathing filament
	float run1 = exp(-pow(sin((a - t * 0.55) * 0.5), 2.0) * 22.0);
	float run2 = exp(-pow(sin((a + t * 0.37 + 2.1) * 0.5), 2.0) * 30.0);
	float breathe = 0.85 + 0.15 * sin(t * 1.05 + float(theme));
	float lineA = thin_line(d - 0.032, 0.0035, aa);
	float haloA = exp(-pow((d - 0.032) * 34.0, 2.0));
	float wob = 0.008 * sin(a * (arms * 2.0 + 2.0) + t * (0.6 + swirl_speed));
	float lineB = thin_line(d - 0.148 - wob, 0.0022, aa);
	float haloB = exp(-pow((d - 0.148 - wob) * 46.0, 2.0));
	float lift = (1.0 + 0.35 * flare + 0.25 * swell) * en;
	vec3 energy_rgb = mix(gem, hot, 0.72) * lineA * (0.62 + 0.5 * (run1 + run2)) * breathe
	                + gem * haloA * (0.22 + 0.25 * (run1 + run2))
	                + mix(gem, hot, 0.45) * lineB * 0.62 * breathe
	                + gem * haloB * 0.16;
	energy_rgb *= lift;

	// ---- compose: crevice shadow at the frame -> bezel -> inner filament -> destination window
	vec3 rimcol = mix(deep * 0.35, bezel, smoothstep(0.0, 0.028, d));
	rimcol = mix(rimcol, deep * 0.8 + gem * 0.1, smoothstep(0.13, 0.20, d) * 0.85); // past the bezel: dark velvet throat
	rimcol *= mix(1.0, 0.75 + 0.25 * bezel_m, smoothstep(0.03, 0.06, d)); // soft crevice where facets meet the throat
	float see = clamp(view_strength * 1.08, 0.0, 1.0) * (front ? 1.0 : 0.82);
	vec3 col = mix(rimcol, dest, win * see);
	col += gem * 0.12 * win * (1.0 - throat) * breathe;   // inner glow spilling just past the filament
	col += mix(gem, hot, 0.5) * res * 0.05 * win * lod_detail;
	col += energy_rgb;
	if (!front) col = mix(col, deep * 1.3 + gem * 0.15, 0.3);  // rear reads cooler/denser

	// entrance swell: centre clears & warms slightly; exit release: a single soft gem ring rim-ward then fade
	col += hot * swell * win * 0.06;
	float ring_pos = 1.0 - release;
	float ring = exp(-pow((d - ring_pos) * 8.0, 2.0)) * (1.0 - release) * step(0.0001, release);
	col += mix(gem, hot, 0.6) * ring * 0.75;
	col *= 1.0 + 0.06 * flare * win;

	// dormant: smoky, desaturated glass with a faint ember of its gem colour
	float cl = dot(col, vec3(0.299, 0.587, 0.114));
	vec3 dormant_col = mix(vec3(cl) * 0.32, deep * 1.5, 0.35) + gem * 0.04;
	col = mix(dormant_col, col, awake);

	ALBEDO = col;
	float a_rim = mix(opacity, 1.0, 0.55);
	float a_win = mix(opacity, 1.0, 0.92);
	float al = mix(a_rim, a_win, win);
	al = max(al, min(lineA + haloA * 0.5, 1.0) * en);
	al = al * mix(0.6, 1.0, awake) + ring * 0.3;
	ALPHA = clamp(al, 0.0, 1.0) * smoothstep(0.0, 0.03, d + 0.03);

	// destination motif: rim-band only, soft-clamped (no whiteout), skipped on the far tier
	if (hi && d < 0.55) {
		vec3 mo = motif(theme, p, r, a, t, d) * smoothstep(0.55, 0.2, d) * clamp(energy, 0.0, 1.5) * (front ? 1.0 : 0.55);
		mo = mix(mo, mo * (gem * 0.7 + 0.45), 0.4);       // pull pastel motifs into the gate's jewel family
		float ml = max(mo.r, max(mo.g, mo.b));
		mo /= 1.0 + ml * 0.6;
		ALBEDO += mo * mix(0.35, 1.0, awake);
		ALPHA = max(ALPHA, min(ml * 0.8, 0.9) * clamp(energy, 0.0, 1.0) * smoothstep(0.0, 0.03, d + 0.03));
	}

	// storm: additive rim lightning, fully skipped at storm_amount 0 and on every other theme
	if (storm_amount > 0.0 && (theme == 5 || theme == 11)) {
		float dist = length(v_view_obj);
		float vis = mix(0.3, 1.0, smoothstep(7.0, 2.5, dist)) * mix(0.55, 1.0, lod_detail);   // calm far, vivid near
		vis *= front ? 1.0 : 0.6;
		vec3 st = storm_light(theme, a, d, t, vis) * storm_amount * clamp(energy, 0.0, 1.5);
		float lum2 = max(st.r, max(st.g, st.b));
		ALBEDO += st;
		ALPHA = max(ALPHA, clamp(lum2 * 0.9, 0.0, 1.0) * clamp(energy, 0.0, 1.0));
	}
	ALBEDO = min(ALBEDO, vec3(1.35));                    // headroom for filaments only; no false white blowouts
}
