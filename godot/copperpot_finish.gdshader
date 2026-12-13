shader_type spatial;
render_mode diffuse_burley, specular_schlick_ggx;

uniform vec4 tint : source_color;
uniform float metal;
uniform float finish;
uniform float grain = 0.0;
uniform bool fireglass = false;
uniform float centre = 0.6;
uniform bool indigo = false;
varying vec3 object_point;

void vertex() {
	object_point = VERTEX;
}

// Solid textures stay registered on tiny moving ornaments with no UV seam.
float fleck(vec3 p) {
	p = fract(p * vec3(.1031,.1030,.0973));
	p += dot(p, p.yzx + 33.33);
	return fract((p.x + p.y) * p.z);
}
float mottling(vec3 p) {
	vec3 cell=floor(p);
	vec3 f=smoothstep(vec3(0.0),vec3(1.0),fract(p));
	vec3 a=vec3(1.,0.,0.);
	vec3 b=a.zxy;
	vec3 c=a.yzx;
	return mix(mix(mix(fleck(cell),fleck(cell+a),f.x),
		mix(fleck(cell+b),fleck(cell+a+b),f.x),f.y),
		mix(mix(fleck(cell+c),fleck(cell+c+a),f.x),
		mix(fleck(cell+c+b),fleck(cell+1.),f.x),f.y),f.z);
}

// The face closest to the Hero gets the workshop's sunrise-and-anvil seal.
// Evaluate it in local coordinates so its inlay never flickers against the mesh.
float seal(vec2 p) {
	vec2 q=vec2(abs(p.x),p.y);
	float radius=length(p);
	float line=min(abs(radius-.88)-.015,abs(radius-.82)-.008);
	float angle=atan(q.x,q.y+.005);
	float ray=max(max(.40-radius,radius-.69),max(-p.y,abs(sin(angle*8.))*.15-.028));
	float sun=max(length(p)-.31,-p.y-.03);
	float crown=max(max(abs(p.y+.122)-.060,abs(p.x)-.58),abs(p.x+.10)-.53-(p.y+.1)*1.8);
	float waist=max(abs(p.y+.295)-.119,abs(p.x)-.16-abs(p.y+.32)*.52);
	float base=max(abs(p.y+.45)-.045,abs(p.x)-.31);
	return min(line,min(min(waist,base),min(crown,min(ray,sun))));
}

void fragment() {
	vec3 p = object_point;
	float patina=mottling(p*47.);
	float weave=mottling(p*mix(vec3(160.), vec3(290.,12.,290.), grain));
	float streak=mix(.6*patina+.4*weave, weave, grain);
	float edge=pow(1.-max(0.,dot(NORMAL,VIEW)),3.);
	ALBEDO=tint.rgb*(.59+.77*streak)*COLOR.rgb;
	ROUGHNESS=clamp(finish+.22*(weave-.5),.15,.96);
	METALLIC=metal;
	EMISSION=ALBEDO*(.05+edge*.24);
	if(indigo && abs(p.x)>.2284) {
		vec2 face=vec2(sign(p.x)*p.z,p.y-centre)/.055;
		float d=seal(face);
		float aa=max(.004,fwidth(d));
		float gilt=1.-smoothstep(-aa,aa,d);
		float border=1.-smoothstep(.025-aa,.025+aa,d);
		ALBEDO=mix(ALBEDO,vec3(.009,.014,.021),border);
		ALBEDO=mix(ALBEDO,vec3(.89,.44,.10)*(.68+.5*streak),gilt);
		ROUGHNESS=mix(ROUGHNESS,.26,gilt);
		EMISSION+=gilt*vec3(.22,.08,.009)*(.84+.15*sin(TIME*1.75));
	}
	if (fireglass) {
		float ember=.5+.5*sin(TIME*1.75 + 33.*p.y + 1.4*patina);
		EMISSION=mix(vec3(.54,.048,.008),vec3(1.8,.68,.08),ember*COLOR.g);
	}
}
