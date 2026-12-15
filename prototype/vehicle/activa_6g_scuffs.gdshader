shader_type spatial;
render_mode blend_mix, depth_draw_never, shadows_disabled, cull_back;

uniform vec4 mark_centers[6];
uniform vec4 mark_normals[6];
uniform int mark_count = 0;

varying vec3 part_position;
varying vec3 part_normal;

void vertex() {
	part_position = VERTEX;
	part_normal = NORMAL;
}

void fragment() {
	float opacity = 0.0;
	float abrasion = 0.0;
	for (int i = 0; i < mark_count; i++) {
		vec3 normal = mark_normals[i].xyz;
		vec3 axis = abs(normal.y) < 0.9 ? vec3(0.0, 1.0, 0.0) : vec3(0.0, 0.0, 1.0);
		vec3 tangent = normalize(cross(axis, normal));
		vec3 binormal = cross(normal, tangent);
		vec3 shift = (part_position - mark_centers[i].xyz) / mark_centers[i].w;
		float along = dot(shift, tangent);
		float across = dot(shift, binormal) * 2.8;
		float depth = abs(dot(shift, normal));
		float edge = 1.0 - smoothstep(0.52, 1.0, length(vec2(along, across)));
		float facing = smoothstep(0.2, 0.65, dot(normalize(part_normal), normal));
		float streaks = smoothstep(0.20, 0.77, 0.57 + 0.39 * sin(across * 20.0 + along * 2.0));
		float scuff = edge * facing * (1.0 - smoothstep(0.14, 0.48, depth));
		opacity = max(opacity, scuff * mix(0.32, 0.82, streaks) * sqrt(mark_normals[i].w));
		abrasion = max(abrasion, scuff * streaks);
	}
	if (opacity < 0.01) {
		discard;
	}
	ALBEDO = mix(vec3(0.045, 0.042, 0.035), vec3(0.26, 0.26, 0.24), abrasion);
	ROUGHNESS = 0.90;
	ALPHA = opacity;
}
