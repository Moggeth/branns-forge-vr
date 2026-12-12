shader_type spatial;
// Destination-shaped billboard for portal motes AND the exit-release burst ("aperture radiance" uplift).
// Additive, unshaded, no depth write. Reads INSTANCE_CUSTOM in the ParticleProcessMaterial layout
// (x = spin rad, y = age 0..1, w = shape variant), so it works for portal_motes.gdshader and the stock burst.
// Per-axis particle scale = width/height (streaks). +y of the quad = heading (head of streaks).
render_mode blend_add, unshaded, depth_draw_never, cull_disabled, fog_disabled, particle_trails_disabled;

uniform float mote_size = 0.05;
uniform int theme : hint_range(0, 13) = 7;

varying vec3 v_ca; // x spin, y age, z variant

void vertex() {
	v_ca = vec3(INSTANCE_CUSTOM.xy, INSTANCE_CUSTOM.w);
	vec2 sc = vec2(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz));
	vec2 v = VERTEX.xy * sc * (mote_size * 2.0);
	float cs = cos(INSTANCE_CUSTOM.x);
	float sn = sin(INSTANCE_CUSTOM.x);
	VERTEX = vec3(cs * v.x - sn * v.y, sn * v.x + cs * v.y, 0.0);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}

float sdf_fill(float sd, float w) { return 1.0 - smoothstep(-w, w, sd); }
float lens(vec2 q, float len, float wid) {   // pointed leaf along y
	float rr = (len * len + wid * wid) / (2.0 * wid);
	return max(length(q - vec2(wid - rr, 0.0)), length(q + vec2(wid - rr, 0.0))) - rr;
}
float seg(vec2 q, vec2 a0, vec2 b0) {
	vec2 pa = q - a0;
	vec2 ba = b0 - a0;
	float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
	return length(pa - ba * h);
}

void fragment() {
	vec2 q = (UV - vec2(0.5)) * 2.0;
	q.y = -q.y;
	float d = length(q);
	float age = v_ca.y;
	float vr = v_ca.z;
	float aw = 0.06;                      // edge softness in quad units
	float shape;
	float hot = 0.0;
	if (theme == 0) {                     // pinewood: luminous leaf with midrib and stem
		float lf = sdf_fill(lens(q, 0.85, 0.36), aw);
		float rib = sdf_fill(abs(q.x) - 0.035, aw * 0.5) * step(q.y, 0.7) * lf;
		shape = lf * 0.7 + rib * 0.3 + sdf_fill(seg(q, vec2(0.0, -0.85), vec2(0.0, -1.0)) - 0.03, aw);
		hot = rib * 0.5;
	} else if (theme == 1) {              // quarry: scarab (variant) or sand grain
		if (vr > 0.8) {
			vec2 b = q * vec2(1.4, 1.0);
			float body = sdf_fill(length(b + vec2(0.0, 0.1)) - 0.55, aw);
			float head = sdf_fill(length(q - vec2(0.0, 0.58)) - 0.2, aw);
			float split = sdf_fill(abs(q.x) - 0.03, aw * 0.5) * step(q.y, 0.35) * body;
			float legs = sdf_fill(seg(vec2(abs(q.x), q.y), vec2(0.3, 0.2), vec2(0.62, 0.38 + 0.08 * sin(age * 30.0))) - 0.04, aw)
			           + sdf_fill(seg(vec2(abs(q.x), q.y), vec2(0.35, -0.2), vec2(0.66, -0.42)) - 0.04, aw);
			shape = body * 0.75 - split * 0.4 + head + legs * 0.6;
			hot = sdf_fill(length(q - vec2(0.0, 0.58)) - 0.08, aw) * 0.6;
		} else {
			float dd = abs(q.x) + abs(q.y) * 0.8;
			shape = sdf_fill(dd - 0.45, aw * 2.0) * 0.8 + 0.2 * pow(clamp(1.0 - d, 0.0, 1.0), 2.0);
		}
	} else if (theme == 2) {              // kitchen: tea bubble with rim, inner tint and highlight
		shape = sdf_fill(abs(d - 0.66) - 0.07, aw) + 0.14 * sdf_fill(d - 0.66, aw) + 0.9 * sdf_fill(length(q - vec2(-0.27, 0.3)) - 0.13, aw);
		hot = sdf_fill(length(q - vec2(-0.27, 0.3)) - 0.07, aw) * 0.5;
	} else if (theme == 3) {              // mushroom: spore core with blossoming ring of seeds
		float rr = 0.45 + 0.35 * smoothstep(0.0, 0.7, age);
		float seeds = smoothstep(0.6, 0.95, cos(atan(q.y, q.x) * 6.0)) * sdf_fill(abs(d - rr) - 0.09, aw);
		shape = exp(-d * d * 20.0) + 0.5 * sdf_fill(abs(d - rr) - 0.035, aw) + 0.6 * seeds;
		hot = exp(-d * d * 45.0) * 0.4;
	} else if (theme == 4) {              // crystal: angular faceted shard with bright edge
		vec2 a = abs(q);
		float tri = max(a.x * 1.6 + q.y * 0.55, -q.y) - 0.62;
		float shard = sdf_fill(tri, aw);
		float edge = sdf_fill(abs(tri + 0.06) - 0.04, aw * 0.6);
		float facet = step(0.0, q.x) * 0.35;
		shape = shard * (0.45 + facet) + edge * 0.6;
		hot = edge * 0.3;
	} else if (theme == 5) {              // sky garden: feather (vane, rachis, barbs)
		float vane = sdf_fill(lens(q, 0.95, 0.32), aw);
		float barbs = 0.65 + 0.35 * sin((q.y - abs(q.x) * 1.2) * 26.0);
		float rachis = sdf_fill(abs(q.x) - 0.03, aw * 0.5) * step(q.y, 0.9);
		shape = vane * barbs * 0.65 + rachis * 0.7;
		hot = rachis * 0.3;
	} else if (theme == 6) {              // ember: dragon-breath flame tongue, hot base
		float w = 0.42 * (1.0 - smoothstep(-0.8, 0.95, q.y)) + 0.05;
		float sway = 0.12 * sin(q.y * 4.0 + age * 12.0) * (q.y + 0.8);
		float fl = sdf_fill(abs(q.x - sway) - w, aw) * smoothstep(-1.0, -0.6, q.y);
		shape = fl * (0.5 + 0.5 * smoothstep(0.8, -0.5, q.y));
		hot = exp(-(q.x * q.x * 20.0 + (q.y + 0.35) * (q.y + 0.35) * 10.0)) * 0.7;
	} else if (theme == 8) {              // orchard: five-lobed blossom petal (variant: whole flower)
		if (vr > 0.85) {
			float ang = atan(q.y, q.x);
			float pr = 0.55 + 0.3 * cos(ang * 5.0);
			shape = sdf_fill(d - pr, aw) * 0.75 + sdf_fill(d - 0.16, aw) * 0.5;
			hot = sdf_fill(d - 0.12, aw) * 0.4;
		} else {
			float notch = sdf_fill(length(q - vec2(0.0, 0.92)) - 0.18, aw);
			shape = sdf_fill(lens(q, 0.9, 0.42), aw) * (1.0 - notch) * (0.75 + 0.25 * q.y);
		}
	} else if (theme == 9) {              // gloamfen: ghost wisp, rounded head, rippling tail, hollow eyes
		float head = sdf_fill(length(q - vec2(0.0, 0.35)) - 0.42, aw);
		float tw = 0.38 * smoothstep(-1.0, 0.35, q.y);
		float tail = sdf_fill(abs(q.x - 0.12 * sin(q.y * 6.0 + age * 9.0)) - tw, aw) * step(q.y, 0.35) * smoothstep(-1.0, -0.2, q.y);
		float eyes = sdf_fill(length(vec2(abs(q.x) - 0.15, q.y - 0.42)) - 0.08, aw);
		shape = clamp(head + tail * 0.6, 0.0, 1.0) * (1.0 - eyes * 0.85) * 0.75;
		hot = exp(-pow(length(q - vec2(0.0, 0.3)), 2.0) * 8.0) * 0.25;
	} else if (theme == 10) {             // starfall: 4-point star with minor diagonals (streaks stretch it)
		float ax = exp(-abs(q.x) * 14.0) * clamp(1.0 - abs(q.y), 0.0, 1.0);
		float ay = exp(-abs(q.y) * 14.0) * clamp(1.0 - abs(q.x), 0.0, 1.0);
		vec2 r = vec2(q.x + q.y, q.x - q.y) * 0.7071;
		float dg = max(exp(-abs(r.x) * 20.0) * clamp(1.0 - abs(r.y) * 1.8, 0.0, 1.0), exp(-abs(r.y) * 20.0) * clamp(1.0 - abs(r.x) * 1.8, 0.0, 1.0));
		shape = max(ax, ay) + 0.35 * dg + exp(-d * d * 22.0);
		hot = exp(-d * d * 40.0) * 0.6;
	} else if (theme == 11) {             // cloudbreak: storm tracer, bright head, tapering tail
		shape = exp(-q.x * q.x * 30.0) * smoothstep(1.0, 0.6, abs(q.y)) * (0.12 + 0.88 * smoothstep(-1.0, 0.75, q.y));
		hot = exp(-(q.x * q.x * 45.0 + (q.y - 0.55) * (q.y - 0.55) * 25.0)) * 0.7;
	} else if (theme == 12) {             // archive: ammonite shell, log spiral with septa
		float ang = atan(q.y, q.x);
		float w = fract((log(max(d, 0.02)) * 3.2 - ang) / TAU);
		float ridge = sdf_fill(min(w, 1.0 - w) - 0.12, 0.05);
		float septa = smoothstep(0.82, 1.0, cos(ang * 8.0)) * step(0.2, d) * 0.4;
		float disc = sdf_fill(d - 0.85, aw);
		shape = disc * (0.25 + ridge * 0.75 + septa);
		hot = exp(-d * d * 30.0) * 0.3;
	} else if (theme == 13) {             // bellworks: marquee bulb, glass halo, filament glint
		shape = sdf_fill(d - 0.5, aw) * 0.8 + 0.35 * pow(clamp(1.0 - d, 0.0, 1.0), 2.0);
		hot = sdf_fill(length(q - vec2(-0.12, 0.14)) - 0.16, aw) * 0.7;
	} else {                              // 7 forge sparks / burst default: spark streak with hot head
		shape = exp(-q.x * q.x * 22.0) * smoothstep(1.0, 0.5, abs(q.y)) * (0.15 + 0.85 * smoothstep(-1.0, 0.6, q.y)) + 0.25 * pow(clamp(1.0 - d, 0.0, 1.0), 2.0);
		hot = exp(-(q.x * q.x * 35.0 + (q.y - 0.4) * (q.y - 0.4) * 22.0)) * 0.6;
	}
	ALBEDO = COLOR.rgb + mix(COLOR.rgb, vec3(1.0), 0.4) * hot * 0.7;   // tinted hot core: no white pops
	ALPHA = clamp(shape + hot, 0.0, 1.0) * COLOR.a;
}
