#version 450
layout(push_constant) uniform Data { vec4 rect; vec4 gauge; uvec4 letters[4]; vec4 timing; } hud;
layout(location=0) out vec2 pos;
void main() {
    const vec2 points[6]=vec2[6](vec2(-1,-1),vec2(1,-1),vec2(1,1),vec2(-1,-1),vec2(1,1),vec2(-1,1));
    vec2 v=points[gl_VertexIndex];
    pos=vec2(180,38)*v;
    gl_Position=vec4(2.0*(hud.rect.xy+hud.rect.zw*v)-1.0,0,1);
}
