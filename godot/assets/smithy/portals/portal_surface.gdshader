shader_type spatial;
// Brann's Forge VR - portal veil surface, "aperture radiance" uplift. Drop-in: identical uniforms/varyings/storm contract.
// Mesh contract (node "Veil"): COLOR.r = 0 rim .. 1 centre; UV aperture 0..1 (UV.y = 0 top).
// Layers: crisp true-colour destination, velvet bezel, braided energy current racing the boundary, per-theme
// metric-sized (5-15 cm) signature shapes in the rim band, approach cascade on swell. Unshaded alpha blend, Mobile-safe.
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
uniform sampler2D destination_view : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float view_strength : hint_range(0.0, 1.0) = 0.78;   // how clearly the destination reads at the centre
uniform float parallax_depth : hint_range(0.0, 0.35) = 0.30;  // bounded parallax of the destination image (UV units)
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

// ================= aperture radiance layer (metric rim space) =================
// Aperture assumed: round arch x = +-0.84 m, springs 1.94 m, crown 2.78 m, veil from the floor (centre 1.39 m).
const float HALF_W = 0.84;
const float HALF_H = 1.39;
const float SPRING_Y = 0.55;      // spring line above the aperture centre (1.94 - 1.39)
const float LEG_LEN = 1.94;
const float PERIM = 6.5189;       // 2 * 1.94 + PI * 0.84 (floor -> left leg -> crown -> right leg -> floor)

// metres along the boundary from the left foot, over the crown, down to the right foot
float perim_pos(vec2 m) {
	if (m.y > SPRING_Y) {
		float ang = atan(m.y - SPRING_Y, m.x);
		return LEG_LEN + (PI - ang) * HALF_W;
	}
	if (m.x < 0.0) {
		return m.y + HALF_H;
	}
	return PERIM - (m.y + HALF_H);
}
float wrap_len(float x) { return x - PERIM * floor(x / PERIM + 0.5); }
mat2 rot2(float x) { float c = cos(x); float s = sin(x); return mat2(vec2(c, s), vec2(-s, c)); }
float seg_dist(vec2 q, vec2 a0, vec2 b0) {
	vec2 pa = q - a0;
	vec2 ba = b0 - a0;
	float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
	return length(pa - ba * h);
}
// filled shape from signed distance (metres), AA by pixel footprint
float fill_sd(float sd, float px) { return 1.0 - smoothstep(-px, px, sd); }
// luminous stroke: crisp core + short halo
float stroke(float dist, float w, float px) {
	return (1.0 - smoothstep(w, w + px * 1.5, dist)) + 0.35 * exp(-dist * dist / (w * w * 9.0 + 1e-6));
}
float lens_sd(vec2 q, float len, float wid) {   // pointed leaf / petal along +x
	float rr = (len * len + wid * wid) / (2.0 * wid);
	return max(length(q - vec2(0.0, wid - rr)), length(q + vec2(0.0, wid - rr))) - rr;
}

// Theme signature in the rim band. m = metres (y up, origin aperture centre), L = metres along boundary,
// y = rim depth in approx metres (d * 0.9), px = pixel footprint. Returns additive glow (soft-compressed later).
vec3 radiance(int th, vec2 m, float L, float y, float d, float t, float px, float nt, vec3 gem, vec3 hot) {
	vec3 c = vec3(0.0);
	float dfoot = min(L, PERIM - L);
	if (th == 0) {            // pinewood: twining luminous vines, unfurling leaves, stag flare at the crown
		float ph = L * 5.5 - t * 0.9;
		float v1 = 0.10 + 0.035 * sin(ph);
		float v2 = 0.10 - 0.035 * sin(ph + 0.4);
		float vines = stroke(abs(y - v1), 0.0035, px) + stroke(abs(y - v2), 0.0028, px) * 0.8;
		float S = 0.21;
		float k = floor(L / S);
		float lc = (k + 0.5) * S;
		float side = mod(k, 2.0) < 0.5 ? 1.0 : -1.0;
		float vy = 0.10 + 0.035 * sin(lc * 5.5 - t * 0.9) * side;
		float grow = smoothstep(0.15, 0.85, 0.5 + 0.5 * sin(k * 0.9 - t * 0.7));
		vec2 q = rot2(-side * 0.75 - 0.2 * sin(t * 0.8 + k)) * vec2(L - lc, y - vy);
		q.x -= 0.035 * grow;
		float leaf = fill_sd(lens_sd(q, 0.012 + 0.032 * grow, 0.004 + 0.012 * grow), px);
		float vein = stroke(abs(q.y), 0.0012, px) * step(abs(q.x), 0.04 * grow) * leaf;
		// stag flare: mirrored antler crown that breathes alight every ~9 s
		vec2 s = vec2(abs(m.x), m.y);
		float ad = seg_dist(s, vec2(0.03, 1.02), vec2(0.20, 1.20));
		ad = min(ad, seg_dist(s, vec2(0.20, 1.20), vec2(0.33, 1.26)));
		ad = min(ad, seg_dist(s, vec2(0.09, 1.08), vec2(0.07, 1.20)));
		ad = min(ad, seg_dist(s, vec2(0.15, 1.15), vec2(0.17, 1.28)));
		ad = min(ad, seg_dist(s, vec2(0.25, 1.22), vec2(0.30, 1.32)));
		float fl = fract(t / 9.0);
		float fenv = smoothstep(0.0, 0.3, fl) * (1.0 - smoothstep(0.45, 0.9, fl));
		float antler = stroke(ad, 0.006, px) * (0.25 + 0.75 * fenv);
		c = mix(gem, vec3(0.55, 1.0, 0.45), 0.5) * vines * 0.55 + vec3(0.65, 1.0, 0.45) * leaf * 0.6 + hot * vein * 0.6
		  + mix(hot, vec3(1.0, 0.95, 0.75), 0.4) * antler * 0.9;
	} else if (th == 1) {     // quarry: sun-scarabs marching through a whirling sand stream, sun disc at the crown
		float sand = vnoise(vec2(L * 3.0 - t * 1.1, y * 22.0)) * 0.6 + vnoise(vec2(L * 7.0 - t * 1.9, y * 40.0 + 3.0)) * 0.4;
		sand = smoothstep(0.45, 0.85, sand) * smoothstep(0.24, 0.05, y);
		float S = 0.55;
		float lu = mod(L - t * 0.13, S) - S * 0.5;
		vec2 q = vec2(lu, y - 0.12);
		float body = fill_sd(length(q * vec2(1.0, 1.45)) - 0.032, px);
		float head = fill_sd(length(q - vec2(0.040, 0.0)) - 0.013, px);
		float split = stroke(abs(q.y), 0.0012, px) * step(q.x, 0.02) * body;
		float legs = 0.0;
		for (int i = 0; i < 3; i++) {
			float fi = float(i);
			float sw = 0.006 * sin(t * 4.0 + fi * 2.1);
			legs += stroke(seg_dist(vec2(q.x, abs(q.y)), vec2(-0.015 + fi * 0.015, 0.018), vec2(-0.025 + fi * 0.02 + sw, 0.040)), 0.0018, px);
		}
		vec2 sc = m - vec2(0.0, 1.17);
		float sd0 = length(sc);
		float sun = fill_sd(sd0 - 0.05, px);
		float rays = smoothstep(0.55, 1.0, sin(atan(sc.y, sc.x) * 12.0 + t * 0.6)) * smoothstep(0.13, 0.06, sd0) * step(0.055, sd0);
		c = vec3(1.0, 0.78, 0.40) * sand * 0.55 + mix(gem, hot, 0.3) * (body - split * 0.6 + head) * 0.75 + hot * legs * 0.5
		  + vec3(1.0, 0.86, 0.5) * (sun * 0.75 + rays * 0.6);
	} else if (th == 2) {     // kitchen: tea bubbles rising up both legs to the crown, curling steam ribbon
		float S = 0.16;
		float cu = dfoot - t * 0.22;
		float k = floor(cu / S);
		float h = hash21(vec2(k, 2.0 + step(PERIM * 0.5, L)));
		float rad = 0.02 + 0.03 * h;
		vec2 q = vec2((fract(cu / S) - 0.5) * S + 0.012 * sin(t * 2.0 + k), y - (0.07 + 0.11 * h));
		float rl = length(q);
		float ring = stroke(abs(rl - rad), 0.0022, px);
		float shine = fill_sd(length(q - vec2(-0.35, 0.35) * rad) - rad * 0.22, px);
		float pop = smoothstep(3.35, 2.7, dfoot) * step(0.25, h);
		float steam = stroke(abs(y - 0.22 - 0.035 * sin(L * 7.0 - t * 1.5)), 0.006, px) * (0.4 + 0.6 * vnoise(vec2(L * 4.0 - t * 0.8, 1.0)));
		c = mix(vec3(1.0, 0.70, 0.42), hot, 0.4) * (ring + ring * 0.15 + shine * 0.8 + fill_sd(rl - rad, px) * 0.12) * pop
		  + vec3(1.0, 0.93, 0.82) * steam * 0.35;
	} else if (th == 3) {     // mushroom: spore rings blossoming at stations, seed dots orbiting the rings
		float S = 0.42;
		float k = floor(L / S);
		float h = hash21(vec2(k, 3.0));
		vec2 q = vec2(L - (k + 0.5) * S, y - 0.12);
		float ph = fract(t * 0.22 + h);
		float rr = 0.012 + 0.085 * smoothstep(0.0, 1.0, ph);
		float fade = smoothstep(0.0, 0.12, ph) * (1.0 - smoothstep(0.6, 1.0, ph));
		float ql = length(q);
		float ring = stroke(abs(ql - rr), 0.0025, px) * fade;
		float ang = atan(q.y, q.x) + t * 0.5 * (h - 0.5);
		float dots = smoothstep(0.55, 0.95, cos(ang * 6.0)) * stroke(abs(ql - rr * 0.75), 0.004, px) * fade;
		float cap = fill_sd(ql - 0.011, px) * (0.5 + 0.5 * sin(t * 1.3 + k));
		vec3 bio = mix(vec3(0.45, 1.0, 0.85), vec3(0.82, 0.55, 1.0), step(0.5, h));
		c = bio * (ring * 0.8 + dots * 0.7 + cap * 0.7);
	} else if (th == 4) {     // crystal: 12-fold kaleidoscope of angular shards turning slowly
		vec2 mm = m - vec2(0.0, 0.12);
		float pa = atan(mm.y, mm.x) + t * 0.05;
		float sec = TAU / 12.0;
		float fa = abs(mod(pa, sec) - sec * 0.5);
		float pr = length(mm);
		vec2 g = vec2(cos(fa), sin(fa)) * pr * 8.0 - vec2(t * 0.18, 0.0);
		float f1 = g.y;
		float f2 = dot(g, vec2(0.866, 0.5));
		float f3 = dot(g, vec2(0.866, -0.5));
		float e = min(min(abs(fract(f1 + 0.5) - 0.5), abs(fract(f2 + 0.5) - 0.5)), abs(fract(f3 + 0.5) - 0.5)) / 8.0;
		float edge = stroke(e, 0.0016, px);
		float cid = hash21(vec2(floor(f1) + floor(f2) * 7.0, floor(f3)));
		vec3 hue = 0.55 + 0.45 * cos(TAU * (cid * 0.6 + t * 0.03 + vec3(0.0, 0.33, 0.67)));
		float glint = exp(-pow(sin((pa - t * 0.35) * 0.5), 2.0) * 30.0);
		c = mix(vec3(0.85, 0.97, 1.0), hue, 0.55) * edge * 0.7 + hue * step(0.55, cid) * (0.12 + 0.5 * glint) * 0.6;
	} else if (th == 5) {     // sky garden: feathers sweeping over the arch in gusts (lightning = storm layer)
		float S = 0.5;
		float cu = L - t * 0.45;
		float k = floor(cu / S);
		float h = hash21(vec2(k, 5.0));
		vec2 q = vec2((fract(cu / S) - 0.5) * S, y - (0.07 + 0.13 * h));
		q = rot2(0.35 * sin(t * 1.1 + k * 1.7)) * q;
		float vane = fill_sd(lens_sd(q, 0.065, 0.016), px) * step(0.25, h);
		float rachis = stroke(abs(q.y), 0.0012, px) * step(abs(q.x), 0.075) * step(0.25, h);
		float barbs = mix(0.75, 0.55 + 0.45 * sin((q.x + abs(q.y) * 1.3) * 170.0), nt);
		float gust = stroke(abs(y - 0.05 - 0.15 * fract(L * 0.3 - t * 0.12)), 0.002, px) * smoothstep(0.0, 0.5, fract(L * 1.3 - t * 0.9));
		c = vec3(0.92, 0.97, 1.0) * vane * barbs * 0.6 + hot * rachis * 0.7 + mix(gem, hot, 0.5) * gust * 0.35;
	} else if (th == 6) {     // ember: dragon breath rolling along the rim in surges
		float n = vnoise(vec2(L * 4.0 - t * 1.6, y * 9.0 - t * 0.7)) * 0.6 + vnoise(vec2(L * 9.0 - t * 2.6, y * 20.0 - t)) * 0.4;
		float sp = mod(t * 1.5, PERIM + 6.0) - 3.0;
		float surge = exp(-pow((L - sp) * 0.9, 2.0));
		float hgt = 0.07 + 0.14 * surge + 0.03 * sin(L * 2.0 + t * 0.5);
		float flame = clamp(1.0 - (y - 0.015) / hgt, 0.0, 1.0) * smoothstep(0.35, 0.75, n + 0.25 * (1.0 - y / hgt));
		flame = flame * flame;
		vec3 fc = mix(vec3(0.75, 0.08, 0.02), vec3(1.0, 0.55, 0.12), smoothstep(0.1, 0.5, flame));
		fc = mix(fc, vec3(1.0, 0.88, 0.55), smoothstep(0.6, 1.0, flame));
		c = fc * flame * (0.7 + 0.5 * surge);
	} else if (th == 7) {     // forge yard: grinder sparks racing up both legs, hammer ring at the crown
		float S = 0.3;
		float cu = dfoot - t * 0.85;
		float k = floor(cu / S);
		float h = hash21(vec2(k, 7.0 + step(PERIM * 0.5, L)));
		float u = fract(cu / S);
		vec2 q = vec2((u - 0.5) * S, y - (0.05 + 0.15 * h) - 0.03 * u * u);
		float tail = exp(-q.y * q.y / (0.0025 * 0.0025)) * smoothstep(-0.12, 0.0, q.x) * (1.0 - smoothstep(0.0, 0.004, q.x));
		float headd = fill_sd(length(q) - 0.006, px);
		float spark = (tail * 0.8 + headd) * step(0.3, h);
		float hp = fract(t / 3.0);
		vec2 hc = m - vec2(0.0, 1.2);
		float hr = length(hc * vec2(1.0, 1.3));
		float hammer = stroke(abs(hr - 0.02 - hp * 0.22), 0.004, px) * smoothstep(0.0, 0.08, hp) * (1.0 - hp);
		c = mix(vec3(1.0, 0.5, 0.12), vec3(1.0, 0.9, 0.6), headd) * spark + hot * hammer * 0.7;
	} else if (th == 8) {     // orchard: blossom petals falling and fluttering through the rim
		vec2 g = vec2(m.x + 0.05 * sin(t * 0.7 + m.y * 3.0), m.y + t * 0.16) / 0.2;
		vec2 id = floor(g);
		float h = hash21(id + 8.0);
		vec2 q = (fract(g) - 0.5) * 0.2 - (vec2(h, fract(h * 7.3)) - 0.5) * 0.06;
		q = rot2(t * 0.9 * (h - 0.4) + h * 6.0) * q;
		q.y /= 0.35 + 0.65 * abs(sin(t * 1.2 + h * 9.0));
		float petal = fill_sd(lens_sd(q, 0.045, 0.02), px * 1.5) * step(0.45, h);
		vec3 pc = mix(vec3(1.0, 0.72, 0.82), vec3(1.0, 0.95, 0.92), step(0.8, h));
		c = mix(pc, vec3(0.7, 0.95, 0.5), step(0.93, h)) * petal * 0.7;
	} else if (th == 9) {     // gloamfen: ghost wisps gliding round the rim with long sinuous trails
		for (int i = 0; i < 3; i++) {
			float fi = float(i);
			float lh = mod(t * (0.32 + 0.07 * fi) + fi * 2.2, PERIM);
			float du = wrap_len(L - lh);
			float yc = 0.12 + 0.04 * sin(L * 5.0 - t * 1.1 + fi * 2.0);
			float trail = exp(-pow((y - yc) / (0.004 + 0.012 * clamp(-du, 0.0, 1.0)), 2.0)) * smoothstep(-1.3, 0.0, du) * step(du, 0.0);
			vec2 q = vec2(du, y - yc);
			float ghost = fill_sd(length(q * vec2(0.8, 1.0)) - 0.03, px) + exp(-dot(q, q) / 0.004) * 0.4;
			float eyes = fill_sd(length(vec2(abs(q.y) - 0.009, q.x - 0.008)) - 0.004, px) * step(0.0, du + 0.05);
			c += vec3(0.6, 1.0, 0.82) * (trail * 0.45 + ghost * 0.7) - vec3(0.3) * eyes * ghost;
		}
		c += vec3(0.4, 0.7, 0.62) * 0.18 * vnoise(vec2(m.x * 3.0 - t * 0.25, m.y * 5.0)) * smoothstep(-0.9, -1.35, m.y);
	} else if (th == 10) {    // starfall: spinning stardust spiral + shooting stars along the rim
		vec2 rq = rot2(t * 0.07) * m;
		vec2 g = rq / 0.09;
		float h = hash21(floor(g));
		vec2 lq = (fract(g) - 0.5) * 0.09;
		float tw = 0.45 + 0.55 * (0.5 + 0.5 * sin(t * 1.6 + h * 40.0));
		float star = (stroke(abs(lq.x), 0.0012, px) * smoothstep(0.02, 0.0, abs(lq.y)) + stroke(abs(lq.y), 0.0012, px) * smoothstep(0.02, 0.0, abs(lq.x))) * step(0.82, h) * tw;
		float arm = pow(0.5 + 0.5 * sin(atan(m.y, m.x) * 3.0 + length(m) * 9.0 - t * 0.6), 4.0) * smoothstep(0.3, 0.05, y);
		float shoot = 0.0;
		for (int i = 0; i < 2; i++) {
			float fi = float(i);
			float per = 4.1 + fi * 1.3;
			float f = fract(t / per + fi * 0.37);
			float lh = f * PERIM * 1.4 - 0.5;
			float du = L - lh;
			float yy = y - (0.09 + 0.06 * fi);
			float env = smoothstep(0.0, 0.08, f) * (1.0 - smoothstep(0.55, 0.7, f));
			shoot += (exp(-yy * yy / 0.00001) * smoothstep(-0.5, 0.0, du) * step(du, 0.0) + exp(-(du * du + yy * yy) / 0.00012)) * env;
		}
		c = vec3(0.82, 0.88, 1.0) * star * 0.9 + mix(gem, hot, 0.4) * arm * 0.3 + vec3(1.0, 0.96, 0.88) * shoot * 0.9;
	} else if (th == 11) {    // cloudbreak: storm tracers racing in counter lanes + rolling billows
		for (int i = 0; i < 3; i++) {
			float fi = float(i);
			float dir = mod(fi, 2.0) < 0.5 ? 1.0 : -1.0;
			float sp = 1.3 + 0.35 * fi;
			float cu = fract((L * dir - t * sp + fi * 1.1) / 1.6);
			float yy = y - (0.05 + 0.055 * fi);
			float tr = exp(-yy * yy / 0.000012) * pow(cu, 5.0) * smoothstep(1.0, 0.97, cu);
			c += mix(vec3(1.0, 0.9, 0.7), vec3(0.75, 0.6, 1.0), fi * 0.5) * tr * 0.9;
		}
		float bil = smoothstep(0.5, 0.85, vnoise(vec2(L * 2.5 - t * 0.35, y * 8.0))) * smoothstep(0.3, 0.05, y);
		c += vec3(0.88, 0.86, 1.0) * bil * 0.25;
	} else if (th == 12) {    // archive: brass ammonites swirling slowly along the rim, jade chambers
		float S = 0.38;
		float cu = L - t * 0.05;
		float k = floor(cu / S);
		vec2 q = vec2((fract(cu / S) - 0.5) * S, y - 0.12);
		float dirn = mod(k, 2.0) < 0.5 ? 1.0 : -1.0;
		q = rot2(t * 0.35 * dirn) * q;
		float rho = length(q);
		float ang = atan(q.y, q.x);
		float w = fract((log(max(rho, 0.002)) * 5.0 - ang * dirn) / TAU);
		float shell = stroke(min(w, 1.0 - w) * rho * 0.6, 0.0016, px) * step(rho, 0.065) * step(0.004, rho);
		float septa = smoothstep(0.85, 1.0, cos(ang * 9.0)) * step(rho, 0.06) * step(0.012, rho) * 0.5;
		float body = fill_sd(rho - 0.064, px) * 0.12;
		c = vec3(0.95, 0.76, 0.42) * (shell + body) + vec3(0.45, 1.0, 0.72) * septa * fill_sd(rho - 0.064, px);
	} else {                  // 13 bellworks: marquee bulbs chasing round the arch, two rows
		float S = 0.14;
		float k = floor(L / S);
		vec2 q = vec2(L - (k + 0.5) * S, y - 0.075);
		float chase = pow(0.5 + 0.5 * cos(TAU * (k / 5.0 - t * 0.45)), 2.0);
		float bulb = fill_sd(length(q) - 0.022, px);
		float halo = exp(-dot(q, q) / 0.0009);
		float k2 = floor((L + S * 0.5) / S);
		vec2 q2 = vec2(L + S * 0.5 - (k2 + 0.5) * S, y - 0.15);
		float chase2 = pow(0.5 + 0.5 * cos(TAU * (k2 / 5.0 + t * 0.3)), 2.0);
		float bulb2 = fill_sd(length(q2) - 0.014, px);
		c = mix(vec3(1.0, 0.62, 0.22), vec3(1.0, 0.93, 0.7), chase) * (bulb * (0.3 + 0.7 * chase) + halo * 0.35 * chase)
		  + vec3(1.0, 0.7, 0.3) * bulb2 * (0.2 + 0.6 * chase2);
	}
	return c;
}

varying float v_depth;
varying vec3 v_view_obj;

void vertex() {
	v_depth = COLOR.r;
	VERTEX.z += swell * swell_bulge * smoothstep(0.0, 1.0, COLOR.r);
	vec3 cam_obj = (inverse(MODEL_MATRIX) * vec4(INV_VIEW_MATRIX[3].xyz, 1.0)).xyz;
	v_view_obj = VERTEX - cam_obj;
}

// art-directed palette per destination (theme order unchanged)
void palette(int th, out vec3 deep, out vec3 gem, out vec3 hot) {
	if (th == 0)       { deep = vec3(0.015, 0.075, 0.040); gem = vec3(0.16, 0.60, 0.28); hot = vec3(1.00, 0.84, 0.48); }
	else if (th == 1)  { deep = vec3(0.120, 0.040, 0.012); gem = vec3(0.92, 0.46, 0.12); hot = vec3(1.00, 0.86, 0.58); }
	else if (th == 2)  { deep = vec3(0.120, 0.020, 0.030); gem = vec3(0.88, 0.30, 0.20); hot = vec3(1.00, 0.82, 0.62); }
	else if (th == 3)  { deep = vec3(0.060, 0.015, 0.120); gem = vec3(0.52, 0.26, 0.92); hot = vec3(0.56, 1.00, 0.86); }
	else if (th == 4)  { deep = vec3(0.005, 0.050, 0.110); gem = vec3(0.10, 0.66, 0.88); hot = vec3(0.82, 0.96, 1.00); }
	else if (th == 5)  { deep = vec3(0.012, 0.050, 0.160); gem = vec3(0.24, 0.58, 1.00); hot = vec3(0.88, 0.95, 1.00); }
	else if (th == 6)  { deep = vec3(0.140, 0.020, 0.004); gem = vec3(1.00, 0.30, 0.04); hot = vec3(1.00, 0.78, 0.40); }
	else if (th == 7)  { deep = vec3(0.100, 0.040, 0.010); gem = vec3(0.94, 0.58, 0.18); hot = vec3(1.00, 0.88, 0.60); }
	else if (th == 8)  { deep = vec3(0.060, 0.030, 0.030); gem = vec3(0.92, 0.46, 0.50); hot = vec3(1.00, 0.88, 0.72); }
	else if (th == 9)  { deep = vec3(0.000, 0.060, 0.045); gem = vec3(0.12, 0.70, 0.46); hot = vec3(0.70, 1.00, 0.78); }
	else if (th == 10) { deep = vec3(0.015, 0.020, 0.120); gem = vec3(0.32, 0.40, 1.00); hot = vec3(0.88, 0.90, 1.00); }
	else if (th == 11) { deep = vec3(0.050, 0.030, 0.140); gem = vec3(0.58, 0.46, 1.00); hot = vec3(1.00, 0.90, 0.70); }
	else if (th == 12) { deep = vec3(0.005, 0.060, 0.045); gem = vec3(0.08, 0.66, 0.48); hot = vec3(1.00, 0.80, 0.44); }
	else               { deep = vec3(0.110, 0.045, 0.000); gem = vec3(0.98, 0.62, 0.14); hot = vec3(1.00, 0.90, 0.66); }
}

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
	float flare = clamp(energy - 1.0, 0.0, 2.0);
	float awake = smoothstep(0.2, 0.95, energy);
	vec2 m = vec2(p.x * HALF_W, -p.y * HALF_H);              // metres, y up
	float L = perim_pos(m);
	float hf = m.y + HALF_H;
	float dfoot = min(L, PERIM - L);
	// Let the two currents meet at the sill. Keep the left and right
	// coordinates distinct only where their crests are actually visible.
	float side = smoothstep(0.12,0.36,abs(m.x) + hf * 0.38);
	L = mix(clamp(0.46 - abs(m.x),0.0,0.46) + hf, L, side);
	float px = max(fwidth(m.x) + fwidth(m.y), 0.0012);
	float aa = max(fwidth(d), 0.0008);
	float vdist = length(v_view_obj);
	float nt = smoothstep(7.0, 2.5, vdist) * lod_detail;     // near-player tier weight

	vec3 deep;
	vec3 gem;
	vec3 hot;
	palette(theme, deep, gem, hot);
	hot = mix(hot, core_color.rgb, 0.12);
	vec3 ec = edge_color.rgb;
	float eg = dot(ec, vec3(0.3333));
	gem = mix(gem, clamp(vec3(eg) + (ec - vec3(eg)) * 1.7, 0.0, 1.0), 0.15);
	deep = mix(deep, deep_color.rgb * 0.45, 0.15);

	// approach cascade: current -> climbing bead -> signature bloom -> outer corona
	float sw = clamp(swell, 0.0, 1.0);
	float st1 = smoothstep(0.0, 0.4, sw);
	float st2 = smoothstep(0.25, 0.7, sw);
	float st3 = smoothstep(0.55, 1.0, sw);
	float front_m = sw * 3.7;
	float lit = smoothstep(front_m, front_m - 0.5, dfoot) * st1;
	float bead = exp(-pow((dfoot - front_m + 0.2) * 7.0, 2.0)) * st1 * (1.0 - st3 * 0.8);

	// ---- destination: crisp, true colour, calm centre
	float win = smoothstep(0.16, 0.36, d);
	float rimw = smoothstep(0.5, 0.15, d);
	// Trace each eye through the opening. Compress oblique rays towards
	// the margins of the overscanned capture, including at arm's length.
	vec2 ray = vec2(v_view_obj.x, -v_view_obj.y) / max(abs(v_view_obj.z), 0.8);
	vec2 par = ray * inversesqrt(1.0 + ray * ray * 2.8) * parallax_depth * vec2(1.0, 0.52);
	vec2 refr = vec2(0.0);
	if (hi) {
		refr = (vec2(vnoise(m * 6.0 + vec2(0.0, t * 0.3)), vnoise(m * 6.0 + vec2(t * 0.25, 3.1))) - 0.5) * refract_amount * rimw;
		if (theme == 6 || theme == 5) {
			float hz = smoothstep(0.6, 0.15, d);
			refr += (theme == 6 ? vec2(sin(p.y * 22.0 + t * 5.0 + sin(p.x * 9.0) * 1.5), 0.0) : vec2(0.0, sin(p.x * 9.0 - t * 2.2))) * refract_amount * 0.5 * hz;
		}
	}
	float rp = fract(t * 0.14 + float(theme) * 0.071);
	float res = exp(-pow((d - mix(0.1, 0.5, rp)) * 9.0, 2.0)) * sin(rp * 3.1416);
	refr += (p / max(r, 0.001)) * res * 0.003 * lod_detail;
	vec2 duv = vec2(0.5) + (UV - 0.5) * vec2(0.61, 0.82) + par + refr;
	if (!front) duv.x = 1.0 - duv.x;
	duv = clamp(duv, vec2(0.002), vec2(0.998));
	vec3 dest = texture(destination_view, duv, -0.4).rgb;      // slight negative bias: legible at range
	vec3 soft = texture(destination_view, duv, 1.6).rgb;
	dest = max(dest + (dest - soft) * mix(0.35, 0.6, nt), vec3(0.0));   // unsharp mask, both tiers
	ivec2 vsz = textureSize(destination_view, 0);
	if (vsz.x < 8) {
		float tw = a + swirl_twist * (1.0 - r) + t * swirl_speed;
		float swv = 0.5 + 0.5 * sin(tw * arms + r * 6.0);
		dest = mix(deep * 1.6, gem * 0.8, swv * 0.6 * smoothstep(1.1, 0.1, r)) + hot * pow(swv, 6.0) * 0.18;
	}
	// grade: vibrance (protects already-saturated hues), gentle S-curve, light dehaze; no tint wash
	float lum = dot(dest, vec3(0.2126, 0.7152, 0.0722));
	float sat = max(dest.r, max(dest.g, dest.b)) - min(dest.r, min(dest.g, dest.b));
	dest = mix(vec3(lum), dest, 1.0 + 0.4 * (1.0 - sat));
	dest = clamp((dest - 0.025) * 1.05, 0.0, 1.0);
	dest = mix(dest, dest * dest * (3.0 - 2.0 * dest), 0.3);
	float throat = smoothstep(0.14, 0.46, d);
	dest *= mix(0.5, 1.0, throat);                               // frame contrast, open bright centre

	// ---- faceted velvet bezel
	float an = a / 6.2832 + 0.5;
	float fid = floor(an * 32.0);
	float facet = hash21(vec2(fid, float(theme) + 1.0));
	float toplit = 0.5 - 0.5 * p.y;
	vec3 bezel = mix(deep * 1.2, gem * 0.7, 0.3) * (0.7 + 0.35 * facet) * (0.8 + 0.3 * toplit);
	float fedge = smoothstep(0.06, 0.0, min(fract(an * 32.0), 1.0 - fract(an * 32.0)));
	bezel *= 1.0 - 0.35 * fedge;
	if (hi) {
		float ca = vnoise(vec2(L * 6.0 - t * 0.5, d * 14.0 - t * 0.6));
		bezel += mix(gem, hot, 0.4) * pow(ca, 3.0) * 0.4;
	}
	vec3 rimcol = mix(deep * 0.35, bezel, smoothstep(0.0, 0.028, d));
	rimcol = mix(rimcol, deep * 0.7 + gem * 0.06, smoothstep(0.13, 0.22, d) * 0.85);

	// ---- energy current racing around the boundary: braided twin strands + comets both ways
	float twist = sin(L * 13.0 - t * 2.6);
	float strands = thin_line(d - 0.040 - 0.011 * twist, 0.0026, aa) + thin_line(d - 0.040 + 0.011 * twist, 0.0026, aa);
	float outer = thin_line(d - 0.016, 0.0020, aa);
	float wob = 0.006 * sin(L * 9.0 + t * 1.1);
	float inner = thin_line(d - 0.150 - wob, 0.0018, aa);
	float c1 = fract((L - t * 1.7) / 1.63);
	float com1 = pow(c1, 6.0) * smoothstep(1.0, 0.97, c1);
	float c2 = fract((L + t * 1.1 + 0.7) / 2.17);
	float com2 = pow(1.0 - c2, 6.0) * smoothstep(0.0, 0.03, c2);
	float comets = com1 + com2 * 0.8;
	float footfade = 0.35 + 0.65 * smoothstep(0.0, 0.3, hf);
	float halo = exp(-pow((d - 0.04) * 30.0, 2.0));
	float corona = exp(-pow((d - 0.09) * 12.0, 2.0)) * (0.5 + 0.5 * sin(L * 4.0 - t * 1.3));
	float breathe = 0.88 + 0.12 * sin(t * 1.05 + float(theme));
	vec3 cur = mix(gem, hot, 0.7) * strands * (0.45 + 0.9 * comets + 0.35 * lit) * breathe
	         + hot * strands * bead * 1.2
	         + mix(gem, hot, 0.5) * outer * (0.35 + 0.4 * comets)
	         + mix(gem, hot, 0.45) * inner * (0.35 + 0.35 * st2) * breathe
	         + gem * halo * (0.12 + 0.3 * comets + 0.2 * lit + 0.6 * bead)
	         + gem * corona * 0.22 * st3 * lod_detail;
	float lift = (1.0 + 0.3 * flare) * en;
	cur *= lift * footfade;

	// ---- compose
	float see = clamp(view_strength * 1.08, 0.0, 1.0) * (front ? 1.0 : 0.82);
	vec3 col = mix(rimcol, dest, win * see);
	col += gem * 0.08 * win * (1.0 - throat) * breathe;
	col += mix(gem, hot, 0.5) * res * 0.03 * rimw * lod_detail;
	vec3 glow = cur;
	if (hi && d < 0.55) {
		float wake = 0.5 + 0.5 * st2;
		vec3 mo = radiance(theme, m, L, d * 0.9, d, t, px, nt, gem, hot);
		mo *= smoothstep(0.55, 0.22, d) * wake * clamp(energy, 0.0, 1.5) * (front ? 1.0 : 0.55);
		glow += mo * smoothstep(0.0, 0.45, hf);
	}
	if (!front) col = mix(col, deep * 1.3 + gem * 0.15, 0.3);
	float gl = max(glow.r, max(glow.g, glow.b));
	glow /= 1.0 + gl * 0.45;                                     // soft knee: luminous, never a whiteout
	col += glow;
	float ring_pos = 1.0 - release;
	float ring = exp(-pow((d - ring_pos) * 8.0, 2.0)) * (1.0 - release) * step(0.0001, release);
	col += mix(gem, hot, 0.6) * ring * 0.6 * (1.0 - win * 0.6);
	col *= 1.0 + 0.05 * flare * (1.0 - win);

	float cl = dot(col, vec3(0.299, 0.587, 0.114));
	vec3 dormant_col = mix(vec3(cl) * 0.32, deep * 1.5, 0.35) + gem * 0.04;
	col = mix(dormant_col, col, awake);

	ALBEDO = col;
	float a_rim = mix(opacity, 1.0, 0.6);
	float a_win = mix(opacity, 1.0, 0.97);
	float al = mix(a_rim, a_win, win);
	al = max(al, min(gl * 0.8, 1.0) * en);
	al = al * mix(0.6, 1.0, awake) + ring * 0.3;
	ALPHA = clamp(al, 0.0, 1.0) * smoothstep(0.0, 0.03, d + 0.03);

	// storm: additive rim lightning, fully skipped at storm_amount 0 and on every other theme
	if (storm_amount > 0.0 && (theme == 5 || theme == 11)) {
		float dist = length(v_view_obj);
		float vis = mix(0.3, 1.0, smoothstep(7.0, 2.5, dist)) * mix(0.55, 1.0, lod_detail);
		vis *= front ? 1.0 : 0.6;
		vec3 st = storm_light(theme, a, d, t, vis) * storm_amount * clamp(energy, 0.0, 1.5);
		float lum2 = max(st.r, max(st.g, st.b));
		ALBEDO += st;
		ALPHA = max(ALPHA, clamp(lum2 * 0.9, 0.0, 1.0) * clamp(energy, 0.0, 1.0));
	}
	ALBEDO = min(ALBEDO, vec3(1.3));
}
