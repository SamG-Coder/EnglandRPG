// Physical storage buffer addresses are already required for ray-tracing
// geometry. Keep their two 32-bit words intact, without shaderInt64.
#extension GL_EXT_buffer_reference_uvec2 : require
layout(buffer_reference,std430,buffer_reference_align=16) readonly buffer BlockPointers {
    uvec2 address[];
};
layout(buffer_reference,std430,buffer_reference_align=16) readonly buffer VertexBlock {
    Corner data[];
};
layout(buffer_reference,std430,buffer_reference_align=16) buffer Demand {
    uint bits[];
};

// Matches accel::STREAM_BLOCK_VERTICES. Permanent vertices retain source
// IDs in the index buffer and use the suffix-relative Vulkan binding.
const uint BLOCK_SHIFT=10u;
const uint BLOCK_MASK=(1u<<BLOCK_SHIFT)-1u;

Vertex loadVertex(uint id) {
    if(roundHair!=0u && (id&THREAD)!=0u)return threadVertex(id);
    if(isBodyCorner(id))return bodyVertex(id);
    if(id>=frame.streaming.x)return openCorner(verts[id-frame.streaming.x]);
    uvec2 ptr=BlockPointers(frame.pageAddresses.xy).address[id>>BLOCK_SHIFT];
    return openCorner(VertexBlock(ptr).data[id&BLOCK_MASK]);
}

void requestBlock(uint page) {
    atomicOr(Demand(frame.pageAddresses.zw).bits[page>>5u],1u<<(page&31u));
}

// Sample complete triangles including UV seams, without affecting the
// random stream used for light transport. One atomic per distinct block.
void requestBlocks(int tri) {
    uvec3 id=uvec3(corner(tri,0),corner(tri,1),corner(tri,2));
    uvec3 page=id>>BLOCK_SHIFT;
    if(id.x<frame.streaming.x)requestBlock(page.x);
    if(id.y<frame.streaming.x && page.y!=page.x)requestBlock(page.y);
    if(id.z<frame.streaming.x && page.z!=page.x && page.z!=page.y)requestBlock(page.z);
}
