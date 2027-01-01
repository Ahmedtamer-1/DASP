#!/usr/bin/env python3
"""Writes src/vk_abi.blood: the parts of Vulkan this program uses, from the official header (package libvulkan-dev).
usage: vk_abi.py vulkan_core.h > ../src/vk_abi.blood
Every pointer, handle, and address is a u64. Structures start out as zero, with their type filled in."""
import re, sys

STRUCTS = '''ApplicationInfo InstanceCreateInfo PhysicalDeviceVulkan12Features PhysicalDeviceVulkan13Features
PhysicalDeviceAccelerationStructureFeaturesKHR PhysicalDeviceRayQueryFeaturesKHR PhysicalDeviceFeatures DeviceQueueCreateInfo
DeviceCreateInfo SamplerCreateInfo DescriptorSetLayoutBinding DescriptorPoolSize DescriptorSetLayoutBindingFlagsCreateInfo
DescriptorSetLayoutCreateInfo DescriptorPoolCreateInfo DescriptorSetAllocateInfo PushConstantRange PipelineLayoutCreateInfo
CommandPoolCreateInfo PhysicalDeviceAccelerationStructurePropertiesKHR BufferCreateInfo MemoryRequirements MemoryAllocateInfo
MemoryAllocateFlagsInfo BufferDeviceAddressInfo CommandBufferAllocateInfo CommandBufferBeginInfo SubmitInfo FenceCreateInfo
SemaphoreCreateInfo BufferCopy ImageCreateInfo ImageViewCreateInfo ImageSubresourceRange DescriptorImageInfo WriteDescriptorSet
ImageSubresourceLayers BufferImageCopy ImageBlit ImageMemoryBarrier2 MemoryBarrier2 DependencyInfo ShaderModuleCreateInfo
SpecializationMapEntry SpecializationInfo PipelineShaderStageCreateInfo ComputePipelineCreateInfo PipelineVertexInputStateCreateInfo
PipelineInputAssemblyStateCreateInfo PipelineViewportStateCreateInfo PipelineRasterizationStateCreateInfo
PipelineMultisampleStateCreateInfo PipelineDepthStencilStateCreateInfo PipelineColorBlendAttachmentState
PipelineColorBlendStateCreateInfo PipelineDynamicStateCreateInfo PipelineRenderingCreateInfo GraphicsPipelineCreateInfo
RenderingAttachmentInfo RenderingInfo Viewport Rect2D AccelerationStructureBuildSizesInfoKHR AccelerationStructureCreateInfoKHR
AccelerationStructureDeviceAddressInfoKHR AccelerationStructureGeometryKHR AccelerationStructureBuildGeometryInfoKHR
AccelerationStructureGeometryTrianglesDataKHR AccelerationStructureGeometryInstancesDataKHR
AccelerationStructureBuildRangeInfoKHR WriteDescriptorSetAccelerationStructureKHR SurfaceCapabilitiesKHR SurfaceFormatKHR
SwapchainCreateInfoKHR PresentInfoKHR QueryPoolCreateInfo QueueFamilyProperties MemoryType MemoryHeap'''.split()
FUNCS = '''EnumerateInstanceVersion CreateInstance GetInstanceProcAddr GetDeviceProcAddr EnumeratePhysicalDevices GetPhysicalDeviceProperties
EnumerateDeviceExtensionProperties GetPhysicalDeviceQueueFamilyProperties GetPhysicalDeviceFeatures GetPhysicalDeviceMemoryProperties
GetPhysicalDeviceProperties2 CreateDevice GetDeviceQueue CreateSampler CreateDescriptorSetLayout CreateDescriptorPool
AllocateDescriptorSets CreatePipelineLayout CreateCommandPool CreateBuffer DestroyBuffer GetBufferMemoryRequirements
AllocateMemory FreeMemory MapMemory BindBufferMemory GetBufferDeviceAddress AllocateCommandBuffers FreeCommandBuffers
BeginCommandBuffer EndCommandBuffer CreateFence DestroyFence QueueSubmit WaitForFences ResetFences CreateSemaphore CreateImage DestroyImage
GetImageMemoryRequirements BindImageMemory CreateImageView DestroyImageView UpdateDescriptorSets CreateShaderModule
DestroyShaderModule CreateComputePipelines CreateGraphicsPipelines DeviceWaitIdle CreateQueryPool GetQueryPoolResults
CmdCopyBuffer CmdCopyBufferToImage CmdCopyImageToBuffer CmdBlitImage CmdPipelineBarrier2 CmdPushConstants CmdBindDescriptorSets
CmdBindPipeline CmdDispatch CmdBeginRendering CmdEndRendering CmdSetViewport CmdSetScissor CmdBindIndexBuffer CmdDrawIndexed
CmdDraw CmdResetQueryPool CmdWriteTimestamp2 GetPhysicalDeviceSurfaceSupportKHR GetPhysicalDeviceSurfaceCapabilitiesKHR
GetPhysicalDeviceSurfaceFormatsKHR GetPhysicalDeviceSurfacePresentModesKHR CreateSwapchainKHR DestroySwapchainKHR
GetSwapchainImagesKHR AcquireNextImageKHR QueuePresentKHR DestroySurfaceKHR'''.split()
INDIRECT = '''CreateAccelerationStructureKHR DestroyAccelerationStructureKHR GetAccelerationStructureBuildSizesKHR
GetAccelerationStructureDeviceAddressKHR CmdBuildAccelerationStructuresKHR'''.split()
CONSTS = '''FORMAT_R16G16B16A16_SFLOAT FORMAT_R16G16_SFLOAT FORMAT_D32_SFLOAT FORMAT_R32G32_SFLOAT FORMAT_R32G32B32A32_SFLOAT
FORMAT_R32G32B32_SFLOAT FORMAT_B8G8R8A8_UNORM FORMAT_R8G8B8A8_UNORM FORMAT_R8G8B8A8_SRGB FORMAT_R8_UNORM IMAGE_LAYOUT_GENERAL IMAGE_LAYOUT_PRESENT_SRC_KHR
DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER DESCRIPTOR_TYPE_STORAGE_IMAGE DESCRIPTOR_TYPE_ACCELERATION_STRUCTURE_KHR
BUFFER_USAGE_TRANSFER_SRC_BIT BUFFER_USAGE_TRANSFER_DST_BIT BUFFER_USAGE_STORAGE_BUFFER_BIT BUFFER_USAGE_INDEX_BUFFER_BIT
BUFFER_USAGE_SHADER_DEVICE_ADDRESS_BIT BUFFER_USAGE_ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_BIT_KHR
BUFFER_USAGE_ACCELERATION_STRUCTURE_STORAGE_BIT_KHR IMAGE_USAGE_TRANSFER_SRC_BIT IMAGE_USAGE_TRANSFER_DST_BIT
IMAGE_USAGE_SAMPLED_BIT IMAGE_USAGE_STORAGE_BIT IMAGE_USAGE_COLOR_ATTACHMENT_BIT IMAGE_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT
IMAGE_ASPECT_COLOR_BIT IMAGE_ASPECT_DEPTH_BIT PRESENT_MODE_FIFO_KHR PRESENT_MODE_MAILBOX_KHR PRESENT_MODE_IMMEDIATE_KHR
ACCELERATION_STRUCTURE_TYPE_TOP_LEVEL_KHR ACCELERATION_STRUCTURE_TYPE_BOTTOM_LEVEL_KHR SUCCESS SUBOPTIMAL_KHR
DESCRIPTOR_BINDING_UPDATE_AFTER_BIND_BIT DESCRIPTOR_BINDING_UPDATE_UNUSED_WHILE_PENDING_BIT DESCRIPTOR_BINDING_PARTIALLY_BOUND_BIT'''.split()

text = open(sys.argv[1]).read()
text = re.sub(r'//.*|/\*.*?\*/', '', text, flags=re.S if False else 0)
values = {m[1]: int(m[2], 0) for m in re.finditer(r'\b(VK_\w+)\s*=\s*(-?(?:0x)?[0-9a-fA-F]+)\b', text)}
for m in re.finditer(r'static const Vk\w+ (VK_\w+) = (0x[0-9a-fA-F]+)ULL', text):
    values[m[1]] = int(m[2], 0)
defines = {m[1]: m[2] for m in re.finditer(r'#define (VK_\w+)\s+(\d+)U?\b', text)}
# "XxxKHR = Xxx" and the like.
for m in re.finditer(r'\b(VK_\w+)\s*=\s*(VK_\w+)', text):
    if m[2] in values:
        values[m[1]] = values[m[2]]
bodies = {m[1]: m[2] for m in re.finditer(r'typedef struct Vk(\w+) \{(.*?)\} Vk\w+;', text, re.S)}
unions = set(re.findall(r'typedef union Vk(\w+)', text))
alias64 = set(re.findall(r'VK_DEFINE_(?:NON_DISPATCHABLE_)?HANDLE\(Vk(\w+)\)', text)) | {'DeviceAddress', 'DeviceSize'} | set(re.findall(r'typedef VkFlags64 Vk(\w+);', text))
done, out = {}, []


def snake(n):
    n = re.sub(r'^(p|pp|s|pfn)(?=[A-Z])', lambda m: {'s': 's_', 'pp': 'pp_'}.get(m[1], 'p_'), n)
    n = n.replace('ID', 'Id')
    return re.sub(r'(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])', '_', n).lower().replace('__', '_')


def kind(t, star):
    """Blood type and zero value, with size and alignment."""
    if star or t in ('size_t',):
        return 'u64', '0u64'
    if t in ('float',):
        return 'f32', '0.0'
    if t == 'int32_t':
        return 'i32', '0i32'
    if t == 'uint64_t':
        return 'u64', '0u64'
    if t == 'uint8_t':
        return 'u8', '0u8'
    if t in ('uint32_t', 'VkBool32', 'VkFlags'):
        return 'u32', '0u32'
    n = t[2:]
    if n in alias64:
        return 'u64', '0u64'
    if n in bodies:
        struct(n)
        return n, f'{n} {{}}'
    if n in ('DeviceOrHostAddressKHR', 'DeviceOrHostAddressConstKHR'):
        return 'u64', '0u64'
    if n == 'ClearValue':
        return '[f32; 4]', '[0.0, 0.0, 0.0, 0.0]'
    if n == 'AccelerationStructureGeometryDataKHR':  # The largest of the union is the one for triangles.
        struct('AccelerationStructureGeometryTrianglesDataKHR')
        return 'AccelerationStructureGeometryTrianglesDataKHR', 'AccelerationStructureGeometryTrianglesDataKHR {}'
    assert n not in unions, n
    return 'u32', '0u32'


def struct(n):
    if n in done:
        return
    done[n] = 1
    fields = []
    for l in bodies[n].split(';'):
        m = re.match(r'\s*(?:const\s+)?(?:struct\s+)?(\w+)\s*(?:const\b)?\s*([* const]*?)\s*(\w+)(?:\[(\w+)\])?\s*$', l.strip().replace('\n', ' '))
        if not m:
            assert not l.strip() or l.strip().startswith('#'), (n, l)
            continue
        t, z = kind(m[1], '*' in m[2])
        name = snake(m[3])
        if name in ('type', 'region', 'test', 'view', 'move', 'layer', 'linear'):
            name += '_'
        if m[4]:
            k = int(defines.get(m[4], m[4]))
            t, z = f'[{t}; {k}]', '[' + ', '.join([z] * k) + ']'
        if name == 's_type':
            v = 'VK_STRUCTURE_TYPE_' + re.sub(r'(?<=[a-z])(?=[A-Z0-9])|(?<=[A-Z0-9])(?=[A-Z][a-z])', '_', n).upper()
            v = re.sub(r'VULKAN_(\d)(\d)', r'VULKAN_\1_\2', v)
            z = f'{values[v]}u32'
        fields.append(f'    {name}: {t} = {z}')
    out.append(f'@repr(C) @derive(Copy)\npub struct {n} {{\n' + '\n'.join(fields) + '\n}')


def func(n, indirect):
    m = re.search(r'VKAPI_ATTR (\w+) VKAPI_CALL vk' + n + r'\((.*?)\);', text, re.S)
    args = ['fp: u64'] if indirect else []
    for a in m[2].split(','):
        a = ' '.join(a.split())
        p = re.match(r'(?:const )?(\w+)(\**|\* const\*)\s*(\w+)(\[\d*\])?$', a) or re.match(r'(?:const )?(\w+)([* const]+?)\s*(\w+)()$', a)
        args.append(f'{snake(p[3])}: {kind(p[1], p[2] or p[4])[0]}')
    r = {'void': '', 'VkResult': ' -> i32', 'VkDeviceAddress': ' -> u64', 'PFN_vkVoidFunction': ' -> u64'}[m[1]]
    return ('    @indirect ' if indirect else '    ') + f'fn {snake(n)}({", ".join(args)}){r}' + ('' if indirect else f' = "vk{n}"')


for s in STRUCTS:
    struct(s)
print('/// The parts of Vulkan this program uses. Written by tools/vk_abi.py from the official header: change that instead.\n/// Every pointer, handle, and address is a `u64`.\nnamespace app.vk\n')
for c in CONSTS:
    v = values['VK_' + c]
    print(f'pub const {re.sub("_BIT(?=_KHR|$)", "", c)}: {"i32" if c in ("SUCCESS", "SUBOPTIMAL_KHR") else "u32"} = {v}{"i32" if c in ("SUCCESS", "SUBOPTIMAL_KHR") else "u32"}')
print('\n' + '\n\n'.join(out))
print('\npub extern service Vk {\n' + '\n'.join(func(f, False) for f in FUNCS) + '\n}')
print('\n/// What is not part of every driver, called by address.\npub extern service VkMore {\n' + '\n'.join(func(f, True) for f in INDIRECT) + '\n}')
