shader_type spatial;
render_mode cull_disabled;

// World-space gusts travel between separate planters and across their seams.
void vertex() {
	vec2 ground = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
	float phase = dot(ground, vec2(0.72, 1.1));
	float gust = sin(TIME * 1.75 + phase) + 0.28 * sin(TIME * 3.4 + 2.1 * phase);
	float tip = smoothstep(0.0, 0.64, VERTEX.y);
	VERTEX += (vec3(0.041, 0.0, 0.018) * mat3(MODEL_MATRIX)) * gust * tip;
	COLOR.rgb *= mix(0.54, 1.08, tip);
}

void fragment() {
	ALBEDO = COLOR.rgb;
	ROUGHNESS = 0.87;
	SPECULAR = 0.16;
}
