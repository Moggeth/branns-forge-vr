shader_type spatial;
// (jewel rebuild: hot core tinted by particle colour) Destination-shaped billboard for portal motes AND the exit-release burst. Additive, unshaded, no depth write.
// Reads INSTANCE_CUSTOM in the ParticleProcessMaterial layout (x = spin rad, y = age 0..1), so it works for both
// portal_motes.gdshader and the stock burst material. Per-axis particle scale = width/height (streaks).
render_mode blend_add, unshaded, depth_draw_never, cull_disabled, fog_disabled, particle_trails_disabled;

uniform float mote_size = 0.05;
uniform int theme : hint_range(0, 13) = 7;

varying vec2 v_ca; // x spin, y age

void vertex() {
	v_ca = INSTANCE_CUSTOM.xy;
	vec2 sc = vec2(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz));
	vec2 v = VERTEX.xy * sc * (mote_size * 2.0);
	float cs = cos(INSTANCE_CUSTOM.x);
	float sn = sin(INSTANCE_CUSTOM.x);
	VERTEX = vec3(cs * v.x - sn * v.y, sn * v.x + cs * v.y, 0.0);
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}

void fragment() {
	vec2 q = (UV - vec2(0.5)) * 2.0;   // +y = UV up is flipped; shapes are symmetric or use streak head below
	q.y = -q.y;                          // +y = head (velocity direction set by the particle spin)
	float d = length(q);
	float age = v_ca.y;
	float shape;
	float hot = 0.0;                     // extra white-hot core
	if (theme == 1) {                    // quarry: chisel chip (rounded diamond)
		float dd = abs(q.x) + abs(q.y);
		shape = smoothstep(0.8, 0.5, dd) * 0.85 + 0.15 * pow(clamp(1.0 - d, 0.0, 1.0), 2.0);
	} else if (theme == 2) {             // kitchen: steam bubble ring + highlight
		shape = smoothstep(0.16, 0.0, abs(d - 0.62)) + 0.12 * step(d, 0.62) + 0.8 * smoothstep(0.16, 0.0, length(q - vec2(-0.25, 0.28)));
	} else if (theme == 3) {             // mushroom: spore with breathing halo ring
		shape = exp(-d * d * 18.0) + 0.45 * smoothstep(0.12, 0.0, abs(d - (0.55 + 0.25 * sin(age * 14.0))));
	} else if (theme == 4 || theme == 10) { // crystal / starfall: 4-point sparkle (+ minor diagonals for stars)
		float ax = exp(-abs(q.x) * 16.0) * clamp(1.0 - abs(q.y), 0.0, 1.0);
		float ay = exp(-abs(q.y) * 16.0) * clamp(1.0 - abs(q.x), 0.0, 1.0);
		shape = max(ax, ay) + exp(-d * d * 22.0);
		if (theme == 10) {
			vec2 r = vec2(q.x + q.y, q.x - q.y) * 0.7071;
			shape += 0.4 * max(exp(-abs(r.x) * 20.0) * clamp(1.0 - abs(r.y) * 1.6, 0.0, 1.0), exp(-abs(r.y) * 20.0) * clamp(1.0 - abs(r.x) * 1.6, 0.0, 1.0));
		}
		hot = exp(-d * d * 40.0);
	} else if (theme == 5 || theme == 11) { // sky / cloudbreak: soft wind streamer, head brighter
		shape = exp(-q.x * q.x * 5.0) * smoothstep(1.0, 0.55, abs(q.y)) * (0.3 + 0.7 * smoothstep(-1.0, 0.8, q.y));
	} else if (theme == 6) {             // ember: thin spark streak with white-hot head
		shape = exp(-q.x * q.x * 28.0) * smoothstep(1.0, 0.45, abs(q.y)) * (0.15 + 0.85 * smoothstep(-1.0, 0.7, q.y));
		hot = exp(-(q.x * q.x * 40.0 + (q.y - 0.45) * (q.y - 0.45) * 30.0));
	} else if (theme == 8) {             // orchard: petal / leaf lens with midrib
		float lens = max(length(q - vec2(0.55, 0.0)), length(q + vec2(0.55, 0.0)));
		shape = smoothstep(1.0, 0.88, lens) * (1.0 - 0.35 * smoothstep(0.07, 0.0, abs(q.x)));
	} else if (theme == 9) {             // gloamfen: firefly core + wide halo
		shape = exp(-d * d * 30.0) + 0.35 * pow(clamp(1.0 - d, 0.0, 1.0), 3.0);
		hot = exp(-d * d * 60.0) * 0.5;
	} else if (theme == 12) {            // archive: brass compass diamond, outlined
		float dd = abs(q.x) * 1.7 + abs(q.y);
		shape = smoothstep(0.13, 0.0, abs(dd - 0.72)) + smoothstep(0.75, 0.45, dd) * 0.3;
		hot = exp(-d * d * 50.0) * 0.6;
	} else if (theme == 13) {            // bellworks: tiny toothed gear
		float ga = atan(q.y, q.x);
		float outer = mix(0.68, 0.9, step(0.0, sin(ga * 8.0)));
		shape = smoothstep(outer + 0.07, outer, d) * smoothstep(0.26, 0.36, d) + exp(-d * d * 70.0);
	} else {                             // 0 pinewood / 7 forge / burst default: soft round mote, warm core
		shape = pow(clamp(1.0 - d, 0.0, 1.0), 1.8);
		hot = exp(-d * d * 30.0) * 0.35;
	}
	ALBEDO = COLOR.rgb + mix(COLOR.rgb, vec3(1.0), 0.45) * hot * 0.8;   // tinted hot core: no false white pops
	ALPHA = clamp(shape + hot, 0.0, 1.0) * COLOR.a;
}
