shader_type spatial;
render_mode blend_mix, depth_draw_never;

uniform float night_amount : hint_range(0.0, 1.0) = 0.0;
uniform vec2 night_fade_range = vec2(75.0, 112.0);

// The frame is geometry. Only the room and its foreground furnishings live in the pane.
void fragment() {
	vec3 up = normalize(mat3(VIEW_MATRIX) * vec3(0.0, 1.0, 0.0));
	vec3 right = normalize(cross(NORMAL, up));
	float facing = max(dot(NORMAL, VIEW), 0.0);
	float camera_distance = length(VERTEX);
	float approach = 1.0 - smoothstep(34.0, 65.0, camera_distance);
	vec2 slope = -vec2(dot(VIEW, right), dot(VIEW, up));
	slope *= approach / max(facing, 0.14);

	float style = UV2.y;
	float room_depth = mix(0.45, 0.78, style);
	vec2 side = mix(vec2(0.0), vec2(1.0), step(vec2(0.0), slope));
	vec2 to_wall = abs(side - UV) / max(abs(slope), vec2(0.0001));
	float depth = min(room_depth, min(to_wall.x, to_wall.y));
	vec2 hit = clamp(UV + slope * depth, vec2(0.0), vec2(1.0));
	float wall = step(room_depth, min(to_wall.x, to_wall.y));
	float ceiling = step(to_wall.y, to_wall.x) * step(0.0, slope.y) * (1.0 - wall);
	float floor_mask = step(to_wall.y, to_wall.x) * (1.0 - step(0.0, slope.y)) * (1.0 - wall);
	float skirting = 1.0 - smoothstep(0.10, 0.17, hit.y);
	float trim = 1.0 - smoothstep(0.0, 0.055, min(hit.x, 1.0 - hit.x));

	// Procedural silhouettes sit closer to the glazing than the virtual back wall.
	float curtain_depth = 0.11;
	vec2 curtain_uv = UV + slope * curtain_depth;
	float curtain_edge = mix(curtain_uv.x, 1.0 - curtain_uv.x, step(0.49, style));
	float pleats = 0.035 * sin(curtain_uv.y * 4.1) + 0.013 * sin(curtain_uv.y * 16.0);
	float curtain = (1.0 - smoothstep(0.10, 0.16, curtain_edge + pleats)) * step(curtain_depth, depth);
	curtain *= mix(0.70, 1.0, style);
	float counter_depth = 0.22;
	vec2 counter_uv = UV + slope * counter_depth;
	float height = 0.26 + 0.065 * sin(floor(counter_uv.x * 12.0) * 2.4);
	float shelf = (1.0 - smoothstep(height, height + 0.025, counter_uv.y))
		* smoothstep(0.06, 0.14, min(counter_uv.x, 1.0 - counter_uv.x))
		* step(counter_depth, depth) * smoothstep(0.28, 0.72, style);

	float interior = (0.58 + 0.28 * wall + 0.08 * ceiling - 0.28 * floor_mask
		- 0.14 * skirting - 0.12 * trim) * (1.0 - 0.73 * max(curtain, shelf));
	float lit = night_amount * UV2.x;
	float soft_light = 0.63 + 0.37 * (1.0 - smoothstep(0.0, 0.77, length((hit - vec2(0.52, 0.76)) * vec2(1.0, 0.68))));
	float reflection = 0.13 + 0.59 * pow(1.0 - facing, 3.0);
	vec3 room = mix(COLOR.rgb * 0.54, COLOR.rgb * vec3(1.20, 1.04, 0.84), interior);
	ALBEDO = mix(room, COLOR.rgb * vec3(1.13, 1.19, 1.30), reflection);
	ROUGHNESS = 0.38;
	SPECULAR = 0.24;
	vec3 warm = mix(vec3(0.94, 0.50, 0.22), vec3(0.96, 0.72, 0.45), style);
	vec3 lamp = mix(warm, vec3(0.58, 0.76, 0.96), smoothstep(0.90, 0.99, style));
	EMISSION = lamp * (lit * interior * soft_light * (1.0 - 0.56 * reflection) * 0.81);
	vec2 fade_range = mix(vec2(60.0, 90.0), night_fade_range, night_amount);
	ALPHA = mix(0.62, 0.92, night_amount) * (1.0 - smoothstep(fade_range.x, fade_range.y, camera_distance));
}
