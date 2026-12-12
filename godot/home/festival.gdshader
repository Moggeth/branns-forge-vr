// Brann's Forge - festival cloth wind (guild banner + garland pennants).
// Godot 4.7 spatial. Forward+ / Mobile / PC VR (multiview) safe: vertex-only sin() math, no loops,
// no screen/depth reads, no BACKLIGHT/SSS. Same vertex code runs in the shadow pass.
//
// Mechanical contract (authored in the GLB, do not regenerate UV2 on import):
//   UV2.x = pin weight. 0 = pinned (rod, grommets, rope) -> never moves. 1 = free edge / tip.
//   UV2.y = per-pennant phase 0..1 (garland only; 0 on the banner).
// Displacement is in OBJECT space; cloth lies in the object XY plane, +Z is the face side.
shader_type spatial;
render_mode cull_disabled, depth_draw_opaque, diffuse_burley, specular_schlick_ggx;

uniform sampler2D albedo_texture : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D normal_texture : hint_normal, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float normal_strength : hint_range(0.0, 2.0) = 1.0;
uniform float roughness : hint_range(0.0, 1.0) = 0.84;
uniform float specular : hint_range(0.0, 1.0) = 0.3;

// false = guild banner (1.35 m drop), true = garland pennants (0.34 m drop, per-flag phase).
uniform bool garland_mode = false;
uniform float wind_strength : hint_range(0.0, 2.0) = 1.0;
// Peak free-edge offset in metres at wind_strength 1 (banner ~0.07, garland ~0.05 recommended).
uniform float amplitude_m : hint_range(0.0, 0.2) = 0.07;
uniform float wave_speed : hint_range(0.0, 3.0) = 0.55;   // ripple cycles per second
uniform float gust_period : hint_range(2.0, 30.0) = 9.0;  // seconds between swells
uniform float phase_offset = 0.0;                          // extra manual desync

const float TAU_ = 6.28318530718;

float drop_len() { return garland_mode ? 0.34 : 1.35; }

// Returns object-space offset for a point on the cloth.
vec3 cloth_offset(vec3 p, float w, float ph, float t) {
	w = clamp(w, 0.0, 1.0);
	float wa = w * sqrt(w);                                   // stiff near pins, loose at hem
	float g0 = sin(t * TAU_ / gust_period + ph * 2.1);
	float g1 = sin(t * TAU_ / (gust_period * 0.43) + 1.7 + ph * 3.3);
	float gust = smoothstep(-0.6, 1.0, 0.6 * g0 + 0.4 * g1); // 0..1 slow swell
	float om = TAU_ * wave_speed;
	float k = garland_mode ? 11.0 : 4.6;                      // rad/m down the cloth
	// travelling waves: crests run downward (-Y) and diagonally out to the free edges
	float w1 = sin(k * p.y + om * t + ph * TAU_);
	float w2 = sin(k * 1.9 * p.y - 7.3 * p.x + om * 1.63 * t + ph * 4.0);
	float amp = amplitude_m * wind_strength * (0.55 + 0.45 * gust);
	float dz;
	float dx = 0.0;
	if (garland_mode) {
		// pennant swings about the rope, ripple wave also runs along the rope
		float sway = sin(om * 0.8 * t + p.x * 1.3 + ph * TAU_);
		dz = amp * (w * (0.35 * gust + 0.35 * sway) + wa * (0.3 * w1 + 0.15 * w2));
		dx = amp * 0.25 * wa * w2;
	} else {
		// positive bias keeps the banner off the wall (clearance in HANDOFF)
		float edge = smoothstep(0.18, 0.43, abs(p.x));
		dz = amp * wa * (0.40 * gust + 0.38 * w1 + (0.16 + 0.18 * edge) * w2);
		dx = amp * 0.22 * wa * edge * sign(p.x) * w2;
	}
	// approximate constant length: swinging out lifts the free end slightly
	float dy = (dz * dz + dx * dx) * 0.5 / drop_len();
	return vec3(dx, dy, dz);
}

void vertex() {
	float w = UV2.x;
	if (w > 0.0005) {
		float ph = UV2.y + phase_offset + fract(dot(NODE_POSITION_WORLD, vec3(0.371, 0.113, 0.529)));
		float t = TIME;
		float dwdy = -1.0 / drop_len();                       // weight grows downward
		float e = 0.02;
		vec3 o  = cloth_offset(VERTEX, w, ph, t);
		vec3 ox = cloth_offset(VERTEX + vec3(e, 0.0, 0.0), w, ph, t);
		vec3 oy = cloth_offset(VERTEX + vec3(0.0, e, 0.0), w + dwdy * e, ph, t);
		VERTEX += o;
		vec2 grad = vec2(ox.z - o.z, oy.z - o.z) / e;          // d(dz)/dx, d(dz)/dy
		NORMAL = normalize(NORMAL - vec3(grad * NORMAL.z, 0.0));
	}
}

void fragment() {
	vec4 a = texture(albedo_texture, UV);
	ALBEDO = a.rgb;
	ROUGHNESS = roughness;
	SPECULAR = specular;
	METALLIC = 0.0;
	NORMAL_MAP = texture(normal_texture, UV).rgb;
	NORMAL_MAP_DEPTH = normal_strength;
}
