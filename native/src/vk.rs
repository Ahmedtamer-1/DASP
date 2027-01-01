//! The parts of Vulkan everything else is built on: device, memory, pictures, programs, and ray structures.
use ash::{khr, vk, Device, Entry, Instance};
use gpu_allocator::{vulkan as ga, MemoryLocation as At};
use std::{cell::RefCell, ffi::CStr, mem::ManuallyDrop, rc::Rc};
use winit::raw_window_handle::{HasDisplayHandle, HasWindowHandle};

pub const FRAMES: usize = 2;
pub const TEXTURES: u32 = 256;
pub const STORES: u32 = 64;

pub struct Rays {
    pub accel: khr::acceleration_structure::Device,
    pub scratch_align: u64,
}

pub struct Gpu {
    pub dev: Device,
    pub inst: Instance,
    _entry: Entry,
    pub phys: vk::PhysicalDevice,
    pub queue: vk::Queue,
    pub family: u32,
    pub memory: RefCell<ManuallyDrop<ga::Allocator>>,
    pub rays: Option<Rays>,
    pub name: String,
    pub surface: Option<(khr::surface::Instance, vk::SurfaceKHR)>,
    pub swap: khr::swapchain::Device,
    pub pool: vk::CommandPool,
    pub layout: vk::PipelineLayout,
    pub set: vk::DescriptorSet,
    linear: vk::Sampler,
    nearest: vk::Sampler,
    clamp: vk::Sampler,
    next_texture: RefCell<u32>,
    next_store: RefCell<u32>,
    graves: RefCell<Vec<(u64, Grave)>>,
    pub clock: RefCell<u64>,
}
enum Grave {
    Buffer(vk::Buffer, ga::Allocation),
    Accel(vk::AccelerationStructureKHR),
    Image(vk::Image, Vec<vk::ImageView>, ga::Allocation),
}
pub type G = Rc<Gpu>;

pub struct Buffer {
    gpu: G,
    pub raw: vk::Buffer,
    mem: Option<ga::Allocation>,
    pub at: u64,
    pub size: u64,
}
impl Buffer {
    pub fn bytes(&mut self) -> &mut [u8] {
        self.mem.as_mut().unwrap().mapped_slice_mut().expect("memory the processor can write")
    }
    pub fn write<T: bytemuck::NoUninit>(&mut self, offset: usize, data: &[T]) {
        let b: &[u8] = bytemuck::cast_slice(data);
        self.bytes()[offset..offset + b.len()].copy_from_slice(b);
    }
}
impl Drop for Buffer {
    fn drop(&mut self) {
        self.gpu.bury(Grave::Buffer(self.raw, self.mem.take().unwrap()));
    }
}

/// A picture. `tex` is its place among the textures and `store` its place among the pictures programs write.
pub struct Image {
    gpu: G,
    pub raw: vk::Image,
    pub view: vk::ImageView,
    views: Vec<vk::ImageView>,
    mem: Option<ga::Allocation>,
    pub format: vk::Format,
    pub w: u32,
    pub h: u32,
    pub tex: u32,
    pub store: u32,
    pub mips: u32,
    pub layers: u32,
}
impl Drop for Image {
    fn drop(&mut self) {
        self.gpu.bury(Grave::Image(self.raw, std::mem::take(&mut self.views), self.mem.take().unwrap()));
    }
}
#[derive(Clone, Copy, PartialEq)]
pub enum Filter {
    Repeat,
    Clamp,
    Nearest,
}
/// Where a picture goes in the tables. Pictures made again at another size keep their places.
#[derive(Clone, Copy, Default)]
pub struct Slot(pub u32, pub u32);

pub struct Accel {
    gpu: G,
    pub raw: vk::AccelerationStructureKHR,
    pub at: u64,
    _store: Buffer,
    pub scratch: Buffer,
    pub built: bool,
}
impl Drop for Accel {
    fn drop(&mut self) {
        self.gpu.bury(Grave::Accel(self.raw));
    }
}

fn has(list: &[vk::ExtensionProperties], name: &CStr) -> bool {
    list.iter().any(|e| e.extension_name_as_c_str() == Ok(name))
}

impl Gpu {
    /// `window` is missing when only pictures are made. `no_rays` leaves ray tracing off even if the card has it.
    pub fn new<W: HasDisplayHandle + HasWindowHandle>(window: Option<&W>, no_rays: bool) -> Result<G, String> {
        unsafe {
            let entry = Entry::load().map_err(|_| "Vulkan is not installed. Update your graphics driver.".to_string())?;
            let mut exts: Vec<*const i8> = vec![];
            if let Some(w) = window {
                exts.extend(ash_window::enumerate_required_extensions(w.display_handle().unwrap().as_raw()).map_err(|e| e.to_string())?);
            }
            let layers: Vec<*const i8> = if std::env::var("DASP_CHECK").is_ok() { vec![c"VK_LAYER_KHRONOS_validation".as_ptr()] } else { vec![] };
            let app = vk::ApplicationInfo::default().application_name(c"DASP").api_version(vk::API_VERSION_1_3);
            let inst = entry
                .create_instance(&vk::InstanceCreateInfo::default().application_info(&app).enabled_extension_names(&exts).enabled_layer_names(&layers), None)
                .map_err(|e| format!("Vulkan could not start ({e}). Update your graphics driver."))?;
            let surface = match window {
                Some(w) => Some((
                    khr::surface::Instance::new(&entry, &inst),
                    ash_window::create_surface(&entry, &inst, w.display_handle().unwrap().as_raw(), w.window_handle().unwrap().as_raw(), None).map_err(|e| e.to_string())?,
                )),
                None => None,
            };
            // The best card that can show the window: a separate one first, then one that traces rays.
            let mut best: Option<(i32, vk::PhysicalDevice, u32, bool)> = None;
            for p in inst.enumerate_physical_devices().map_err(|e| e.to_string())? {
                let props = inst.get_physical_device_properties(p);
                if props.api_version < vk::API_VERSION_1_3 {
                    continue;
                }
                let list = inst.enumerate_device_extension_properties(p).unwrap_or_default();
                let rays = !no_rays && has(&list, khr::ray_query::NAME) && has(&list, khr::acceleration_structure::NAME);
                let family = inst.get_physical_device_queue_family_properties(p).iter().enumerate().position(|(i, q)| {
                    q.queue_flags.contains(vk::QueueFlags::GRAPHICS | vk::QueueFlags::COMPUTE) && surface.as_ref().is_none_or(|(s, raw)| s.get_physical_device_surface_support(p, i as u32, *raw).unwrap_or(false))
                });
                let Some(family) = family else { continue };
                let score = match props.device_type {
                    vk::PhysicalDeviceType::DISCRETE_GPU => 100,
                    vk::PhysicalDeviceType::INTEGRATED_GPU => 50,
                    _ => 0,
                } + rays as i32 * 10;
                if best.is_none_or(|b| score > b.0) {
                    best = Some((score, p, family as u32, rays));
                }
            }
            let (_, phys, family, rays) = best.ok_or("No graphics card with Vulkan 1.3 was found. Update your graphics driver.")?;
            let name = inst.get_physical_device_properties(phys).device_name_as_c_str().unwrap_or(c"?").to_string_lossy().into_owned();
            let mut dexts = vec![];
            if window.is_some() {
                dexts.push(khr::swapchain::NAME.as_ptr());
            }
            if rays {
                dexts.extend([khr::acceleration_structure::NAME.as_ptr(), khr::ray_query::NAME.as_ptr(), khr::deferred_host_operations::NAME.as_ptr()]);
            }
            let mut f12 = vk::PhysicalDeviceVulkan12Features::default()
                .buffer_device_address(true)
                .scalar_block_layout(true)
                .descriptor_indexing(true)
                .runtime_descriptor_array(true)
                .descriptor_binding_partially_bound(true)
                .descriptor_binding_sampled_image_update_after_bind(true)
                .descriptor_binding_storage_image_update_after_bind(true)
                .descriptor_binding_update_unused_while_pending(true)
                .shader_sampled_image_array_non_uniform_indexing(true)
                .timeline_semaphore(true);
            let mut f13 = vk::PhysicalDeviceVulkan13Features::default().dynamic_rendering(true).synchronization2(true).maintenance4(true).shader_demote_to_helper_invocation(true);
            let mut fa = vk::PhysicalDeviceAccelerationStructureFeaturesKHR::default().acceleration_structure(true).descriptor_binding_acceleration_structure_update_after_bind(true);
            let mut fq = vk::PhysicalDeviceRayQueryFeaturesKHR::default().ray_query(true);
            let can = inst.get_physical_device_features(phys);
            let core = vk::PhysicalDeviceFeatures::default()
                .shader_int64(true)
                .sampler_anisotropy(can.sampler_anisotropy != 0)
                .independent_blend(true)
                .shader_storage_image_write_without_format(true)
                .shader_storage_image_read_without_format(true)
                .depth_bias_clamp(can.depth_bias_clamp != 0);
            let prio = [1.0];
            let queues = [vk::DeviceQueueCreateInfo::default().queue_family_index(family).queue_priorities(&prio)];
            let mut info = vk::DeviceCreateInfo::default().queue_create_infos(&queues).enabled_extension_names(&dexts).enabled_features(&core).push_next(&mut f12).push_next(&mut f13);
            if rays {
                info = info.push_next(&mut fa).push_next(&mut fq);
            }
            let dev = inst.create_device(phys, &info, None).map_err(|e| format!("{name} could not be used ({e})"))?;
            let queue = dev.get_device_queue(family, 0);
            let memory = ga::Allocator::new(&ga::AllocatorCreateDesc {
                instance: inst.clone(),
                device: dev.clone(),
                physical_device: phys,
                debug_settings: Default::default(),
                buffer_device_address: true,
                allocation_sizes: gpu_allocator::AllocationSizes::default(),
            })
            .map_err(|e| e.to_string())?;
            let sampler = |filter, wrap, sharp: f32| {
                let mode = if filter == vk::Filter::LINEAR { vk::SamplerMipmapMode::LINEAR } else { vk::SamplerMipmapMode::NEAREST };
                dev.create_sampler(
                    &vk::SamplerCreateInfo::default().mag_filter(filter).min_filter(filter).mipmap_mode(mode).address_mode_u(wrap).address_mode_v(wrap).address_mode_w(wrap).max_lod(16.0).anisotropy_enable(sharp > 1.0 && can.sampler_anisotropy != 0).max_anisotropy(sharp),
                    None,
                )
                .unwrap()
            };
            let (linear, clamp, nearest) = (
                sampler(vk::Filter::LINEAR, vk::SamplerAddressMode::REPEAT, 8.0),
                sampler(vk::Filter::LINEAR, vk::SamplerAddressMode::CLAMP_TO_EDGE, 1.0),
                sampler(vk::Filter::NEAREST, vk::SamplerAddressMode::CLAMP_TO_EDGE, 1.0),
            );
            // One set for everything: textures, pictures that programs write, and the scene for rays.
            let all = vk::ShaderStageFlags::ALL;
            let mut binds = vec![
                vk::DescriptorSetLayoutBinding::default().binding(0).descriptor_type(vk::DescriptorType::COMBINED_IMAGE_SAMPLER).descriptor_count(TEXTURES).stage_flags(all),
                vk::DescriptorSetLayoutBinding::default().binding(1).descriptor_type(vk::DescriptorType::STORAGE_IMAGE).descriptor_count(STORES).stage_flags(all),
            ];
            let mut flags = vec![vk::DescriptorBindingFlags::PARTIALLY_BOUND | vk::DescriptorBindingFlags::UPDATE_AFTER_BIND | vk::DescriptorBindingFlags::UPDATE_UNUSED_WHILE_PENDING; 2];
            let mut sizes = vec![
                vk::DescriptorPoolSize { ty: vk::DescriptorType::COMBINED_IMAGE_SAMPLER, descriptor_count: TEXTURES },
                vk::DescriptorPoolSize { ty: vk::DescriptorType::STORAGE_IMAGE, descriptor_count: STORES },
            ];
            if rays {
                binds.push(vk::DescriptorSetLayoutBinding::default().binding(2).descriptor_type(vk::DescriptorType::ACCELERATION_STRUCTURE_KHR).descriptor_count(FRAMES as u32).stage_flags(all));
                flags.push(flags[0]);
                sizes.push(vk::DescriptorPoolSize { ty: vk::DescriptorType::ACCELERATION_STRUCTURE_KHR, descriptor_count: FRAMES as u32 });
            }
            let mut fl = vk::DescriptorSetLayoutBindingFlagsCreateInfo::default().binding_flags(&flags);
            let sl = [dev.create_descriptor_set_layout(&vk::DescriptorSetLayoutCreateInfo::default().flags(vk::DescriptorSetLayoutCreateFlags::UPDATE_AFTER_BIND_POOL).bindings(&binds).push_next(&mut fl), None).unwrap()];
            let dp = dev.create_descriptor_pool(&vk::DescriptorPoolCreateInfo::default().flags(vk::DescriptorPoolCreateFlags::UPDATE_AFTER_BIND).max_sets(1).pool_sizes(&sizes), None).unwrap();
            let set = dev.allocate_descriptor_sets(&vk::DescriptorSetAllocateInfo::default().descriptor_pool(dp).set_layouts(&sl)).unwrap()[0];
            let pc = [vk::PushConstantRange { stage_flags: all, offset: 0, size: 128 }];
            let layout = dev.create_pipeline_layout(&vk::PipelineLayoutCreateInfo::default().set_layouts(&sl).push_constant_ranges(&pc), None).unwrap();
            let pool = dev.create_command_pool(&vk::CommandPoolCreateInfo::default().queue_family_index(family).flags(vk::CommandPoolCreateFlags::RESET_COMMAND_BUFFER), None).unwrap();
            let rays = rays.then(|| {
                let mut p = vk::PhysicalDeviceAccelerationStructurePropertiesKHR::default();
                inst.get_physical_device_properties2(phys, &mut vk::PhysicalDeviceProperties2::default().push_next(&mut p));
                Rays { accel: khr::acceleration_structure::Device::new(&inst, &dev), scratch_align: p.min_acceleration_structure_scratch_offset_alignment as u64 }
            });
            Ok(Rc::new(Gpu {
                swap: khr::swapchain::Device::new(&inst, &dev),
                dev,
                inst,
                _entry: entry,
                phys,
                queue,
                family,
                memory: RefCell::new(ManuallyDrop::new(memory)),
                rays,
                name,
                surface,
                pool,
                layout,
                set,
                linear,
                nearest,
                clamp,
                next_texture: RefCell::new(0),
                next_store: RefCell::new(0),
                graves: RefCell::new(vec![]),
                clock: RefCell::new(0),
            }))
        }
    }

    // --- Memory ---
    pub fn buffer(self: &G, size: u64, usage: vk::BufferUsageFlags, upload: bool) -> Buffer {
        self.buffer_at(size, usage, if upload { At::CpuToGpu } else { At::GpuOnly })
    }
    pub fn readback(self: &G, size: u64) -> Buffer {
        self.buffer_at(size, vk::BufferUsageFlags::TRANSFER_DST, At::GpuToCpu)
    }
    fn buffer_at(self: &G, size: u64, usage: vk::BufferUsageFlags, location: At) -> Buffer {
        unsafe {
            let size = size.max(16);
            let usage = usage | vk::BufferUsageFlags::SHADER_DEVICE_ADDRESS | vk::BufferUsageFlags::STORAGE_BUFFER | vk::BufferUsageFlags::TRANSFER_DST;
            let raw = self.dev.create_buffer(&vk::BufferCreateInfo::default().size(size).usage(usage), None).unwrap();
            let requirements = self.dev.get_buffer_memory_requirements(raw);
            let mem = self.memory.borrow_mut().allocate(&ga::AllocationCreateDesc { name: "buffer", requirements, location, linear: true, allocation_scheme: ga::AllocationScheme::GpuAllocatorManaged }).expect("graphics memory");
            self.dev.bind_buffer_memory(raw, mem.memory(), mem.offset()).unwrap();
            let at = self.dev.get_buffer_device_address(&vk::BufferDeviceAddressInfo::default().buffer(raw));
            Buffer { gpu: self.clone(), raw, mem: Some(mem), at, size }
        }
    }
    pub fn geometry_usage(&self) -> vk::BufferUsageFlags {
        vk::BufferUsageFlags::INDEX_BUFFER | if self.rays.is_some() { vk::BufferUsageFlags::ACCELERATION_STRUCTURE_BUILD_INPUT_READ_ONLY_KHR } else { vk::BufferUsageFlags::empty() }
    }
    /// Data that stays as it is, in the card's own memory.
    pub fn fixed<T: bytemuck::NoUninit>(self: &G, data: &[T]) -> Buffer {
        let size = std::mem::size_of_val(data) as u64;
        let out = self.buffer(size, self.geometry_usage(), false);
        if size > 0 {
            let mut up = self.buffer(size, vk::BufferUsageFlags::TRANSFER_SRC, true);
            up.write(0, data);
            self.now(|c| unsafe { self.dev.cmd_copy_buffer(c, up.raw, out.raw, &[vk::BufferCopy { src_offset: 0, dst_offset: 0, size }]) });
        }
        out
    }
    /// Runs commands and waits for them.
    pub fn now(&self, f: impl FnOnce(vk::CommandBuffer)) {
        unsafe {
            let c = self.dev.allocate_command_buffers(&vk::CommandBufferAllocateInfo::default().command_pool(self.pool).command_buffer_count(1)).unwrap();
            self.dev.begin_command_buffer(c[0], &vk::CommandBufferBeginInfo::default().flags(vk::CommandBufferUsageFlags::ONE_TIME_SUBMIT)).unwrap();
            f(c[0]);
            self.dev.end_command_buffer(c[0]).unwrap();
            let fence = self.dev.create_fence(&Default::default(), None).unwrap();
            self.dev.queue_submit(self.queue, &[vk::SubmitInfo::default().command_buffers(&c)], fence).unwrap();
            self.dev.wait_for_fences(&[fence], true, u64::MAX).unwrap();
            self.dev.destroy_fence(fence, None);
            self.dev.free_command_buffers(self.pool, &c);
        }
    }
    fn bury(&self, g: Grave) {
        self.graves.borrow_mut().push((*self.clock.borrow(), g));
    }
    /// Frees what no frame in flight can still be using. Call once a frame.
    pub fn sweep(&self, all: bool) {
        let now = *self.clock.borrow();
        let old: Vec<Grave> = {
            let mut g = self.graves.borrow_mut();
            let (gone, kept) = std::mem::take(&mut *g).into_iter().partition(|(t, _)| all || t + FRAMES as u64 + 1 < now);
            *g = kept;
            let gone: Vec<(u64, Grave)> = gone;
            gone.into_iter().map(|x| x.1).collect()
        };
        for g in old {
            unsafe {
                match g {
                    Grave::Buffer(b, m) => {
                        self.dev.destroy_buffer(b, None);
                        self.memory.borrow_mut().free(m).ok();
                    }
                    Grave::Accel(a) => self.rays.as_ref().unwrap().accel.destroy_acceleration_structure(a, None),
                    Grave::Image(i, views, m) => {
                        views.into_iter().for_each(|v| self.dev.destroy_image_view(v, None));
                        self.dev.destroy_image(i, None);
                        self.memory.borrow_mut().free(m).ok();
                    }
                }
            }
        }
    }

    // --- Pictures ---
    pub fn slot(&self) -> Slot {
        let (mut t, mut s) = (self.next_texture.borrow_mut(), self.next_store.borrow_mut());
        *t += 1;
        *s += 1;
        assert!(*t < TEXTURES && *s < STORES, "too many pictures");
        Slot(*t, *s)
    }
    fn texture_slot(&self) -> Slot {
        let mut t = self.next_texture.borrow_mut();
        *t += 1;
        assert!(*t < TEXTURES, "too many textures");
        Slot(*t, 0)
    }
    /// A picture to draw or write into.
    pub fn target(self: &G, w: u32, h: u32, format: vk::Format, slot: Slot, filter: Filter) -> Image {
        self.image(w, h, format, 1, 1, slot, filter, true)
    }
    #[allow(clippy::too_many_arguments)]
    pub fn image(self: &G, w: u32, h: u32, format: vk::Format, mips: u32, layers: u32, slot: Slot, filter: Filter, written: bool) -> Image {
        unsafe {
            let depth = format == vk::Format::D32_SFLOAT;
            let mut usage = vk::ImageUsageFlags::SAMPLED | vk::ImageUsageFlags::TRANSFER_DST | vk::ImageUsageFlags::TRANSFER_SRC;
            if depth {
                usage |= vk::ImageUsageFlags::DEPTH_STENCIL_ATTACHMENT;
            } else if written {
                usage |= vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::STORAGE;
            }
            let (w, h) = (w.max(1), h.max(1));
            let raw = self
                .dev
                .create_image(
                    &vk::ImageCreateInfo::default().image_type(vk::ImageType::TYPE_2D).format(format).extent(vk::Extent3D { width: w, height: h, depth: 1 }).mip_levels(mips).array_layers(layers).samples(vk::SampleCountFlags::TYPE_1).usage(usage),
                    None,
                )
                .unwrap();
            let requirements = self.dev.get_image_memory_requirements(raw);
            let mem = self.memory.borrow_mut().allocate(&ga::AllocationCreateDesc { name: "image", requirements, location: At::GpuOnly, linear: false, allocation_scheme: ga::AllocationScheme::GpuAllocatorManaged }).expect("graphics memory");
            self.dev.bind_image_memory(raw, mem.memory(), mem.offset()).unwrap();
            let aspect = if depth { vk::ImageAspectFlags::DEPTH } else { vk::ImageAspectFlags::COLOR };
            let kind = if layers > 1 { vk::ImageViewType::TYPE_2D_ARRAY } else { vk::ImageViewType::TYPE_2D };
            let view = |mip: u32, count: u32| {
                self.dev
                    .create_image_view(&vk::ImageViewCreateInfo::default().image(raw).view_type(kind).format(format).subresource_range(vk::ImageSubresourceRange { aspect_mask: aspect, base_mip_level: mip, level_count: count, base_array_layer: 0, layer_count: layers }), None)
                    .unwrap()
            };
            let mut views = vec![view(0, mips)];
            let sampler = match filter {
                Filter::Repeat => self.linear,
                Filter::Clamp => self.clamp,
                Filter::Nearest => self.nearest,
            };
            let t = [vk::DescriptorImageInfo { sampler, image_view: views[0], image_layout: vk::ImageLayout::GENERAL }];
            self.dev.update_descriptor_sets(&[vk::WriteDescriptorSet::default().dst_set(self.set).dst_binding(0).dst_array_element(slot.0).descriptor_type(vk::DescriptorType::COMBINED_IMAGE_SAMPLER).image_info(&t)], &[]);
            if written && !depth && slot.1 > 0 {
                let top = view(0, 1);
                views.push(top);
                let s = [vk::DescriptorImageInfo { sampler: vk::Sampler::null(), image_view: top, image_layout: vk::ImageLayout::GENERAL }];
                self.dev.update_descriptor_sets(&[vk::WriteDescriptorSet::default().dst_set(self.set).dst_binding(1).dst_array_element(slot.1).descriptor_type(vk::DescriptorType::STORAGE_IMAGE).image_info(&s)], &[]);
            }
            // Pictures stay in the general layout all their life. Cards of today lose next to nothing by it.
            self.now(|c| self.relayout(c, raw, aspect, vk::ImageLayout::UNDEFINED, vk::ImageLayout::GENERAL));
            Image { gpu: self.clone(), raw, view: views[0], views, mem: Some(mem), format, w, h, tex: slot.0, store: slot.1, mips, layers }
        }
    }
    /// A texture from pixels, with smaller copies for the distance.
    pub fn texture(self: &G, w: u32, h: u32, format: vk::Format, data: &[u8], filter: Filter, mipped: bool) -> Image {
        let mips = if mipped { 32 - w.max(h).leading_zeros() } else { 1 };
        let im = self.image(w, h, format, mips, 1, self.texture_slot(), filter, false);
        self.fill(&im, data);
        im
    }
    pub fn fill(self: &G, im: &Image, data: &[u8]) {
        let mut up = self.buffer(data.len() as u64, vk::BufferUsageFlags::TRANSFER_SRC, true);
        up.write(0, data);
        self.now(|c| unsafe {
            let sub = vk::ImageSubresourceLayers { aspect_mask: vk::ImageAspectFlags::COLOR, mip_level: 0, base_array_layer: 0, layer_count: 1 };
            self.dev.cmd_copy_buffer_to_image(c, up.raw, im.raw, vk::ImageLayout::GENERAL, &[vk::BufferImageCopy { image_subresource: sub, image_extent: vk::Extent3D { width: im.w, height: im.h, depth: 1 }, ..Default::default() }]);
            self.barrier(c);
            self.mipmap(c, im);
        });
    }
    pub fn mipmap(&self, c: vk::CommandBuffer, im: &Image) {
        let (mut w, mut h) = (im.w as i32, im.h as i32);
        for m in 1..im.mips {
            let (nw, nh) = ((w / 2).max(1), (h / 2).max(1));
            let sub = |mip_level| vk::ImageSubresourceLayers { aspect_mask: vk::ImageAspectFlags::COLOR, mip_level, base_array_layer: 0, layer_count: im.layers };
            let to = |w, h| [vk::Offset3D::default(), vk::Offset3D { x: w, y: h, z: 1 }];
            unsafe {
                self.dev.cmd_blit_image(c, im.raw, vk::ImageLayout::GENERAL, im.raw, vk::ImageLayout::GENERAL, &[vk::ImageBlit { src_subresource: sub(m - 1), src_offsets: to(w, h), dst_subresource: sub(m), dst_offsets: to(nw, nh) }], vk::Filter::LINEAR);
            }
            self.barrier(c);
            (w, h) = (nw, nh);
        }
    }
    pub fn relayout(&self, c: vk::CommandBuffer, image: vk::Image, aspect: vk::ImageAspectFlags, from: vk::ImageLayout, to: vk::ImageLayout) {
        let b = [vk::ImageMemoryBarrier2::default()
            .src_stage_mask(vk::PipelineStageFlags2::ALL_COMMANDS)
            .src_access_mask(vk::AccessFlags2::MEMORY_WRITE)
            .dst_stage_mask(vk::PipelineStageFlags2::ALL_COMMANDS)
            .dst_access_mask(vk::AccessFlags2::MEMORY_READ | vk::AccessFlags2::MEMORY_WRITE)
            .old_layout(from)
            .new_layout(to)
            .image(image)
            .subresource_range(vk::ImageSubresourceRange { aspect_mask: aspect, level_count: vk::REMAINING_MIP_LEVELS, layer_count: vk::REMAINING_ARRAY_LAYERS, ..Default::default() })];
        unsafe { self.dev.cmd_pipeline_barrier2(c, &vk::DependencyInfo::default().image_memory_barriers(&b)) }
    }
    /// Everything before is finished, and seen by everything after.
    pub fn barrier(&self, c: vk::CommandBuffer) {
        let b = [vk::MemoryBarrier2::default()
            .src_stage_mask(vk::PipelineStageFlags2::ALL_COMMANDS)
            .src_access_mask(vk::AccessFlags2::MEMORY_WRITE)
            .dst_stage_mask(vk::PipelineStageFlags2::ALL_COMMANDS)
            .dst_access_mask(vk::AccessFlags2::MEMORY_READ | vk::AccessFlags2::MEMORY_WRITE)];
        unsafe { self.dev.cmd_pipeline_barrier2(c, &vk::DependencyInfo::default().memory_barriers(&b)) }
    }

    // --- Programs ---
    fn module(&self, code: &[u8]) -> vk::ShaderModule {
        let words = ash::util::read_spv(&mut std::io::Cursor::new(code)).unwrap();
        unsafe { self.dev.create_shader_module(&vk::ShaderModuleCreateInfo::default().code(&words), None).unwrap() }
    }
    /// A program that writes pictures. `mode` is its constant 0.
    pub fn compute(&self, code: &[u8], mode: u32) -> vk::Pipeline {
        unsafe {
            let module = self.module(code);
            let map = [vk::SpecializationMapEntry { constant_id: 0, offset: 0, size: 4 }];
            let data = mode.to_le_bytes();
            let spec = vk::SpecializationInfo::default().map_entries(&map).data(&data);
            let stage = vk::PipelineShaderStageCreateInfo::default().stage(vk::ShaderStageFlags::COMPUTE).module(module).name(c"main").specialization_info(&spec);
            let p = self.dev.create_compute_pipelines(vk::PipelineCache::null(), &[vk::ComputePipelineCreateInfo::default().stage(stage).layout(self.layout)], None).expect("a program for the card")[0];
            self.dev.destroy_shader_module(module, None);
            p
        }
    }
    pub fn draw(&self, vs: &[u8], fs: Option<&[u8]>, colors: &[vk::Format], depth: bool, strip: bool, blend: bool, mode: u32) -> vk::Pipeline {
        unsafe {
            let map = [vk::SpecializationMapEntry { constant_id: 0, offset: 0, size: 4 }];
            let data = mode.to_le_bytes();
            let spec = vk::SpecializationInfo::default().map_entries(&map).data(&data);
            let (v, f) = (self.module(vs), fs.map(|f| self.module(f)));
            let mut stages = vec![vk::PipelineShaderStageCreateInfo::default().stage(vk::ShaderStageFlags::VERTEX).module(v).name(c"main").specialization_info(&spec)];
            if let Some(f) = f {
                stages.push(vk::PipelineShaderStageCreateInfo::default().stage(vk::ShaderStageFlags::FRAGMENT).module(f).name(c"main").specialization_info(&spec));
            }
            let vi = vk::PipelineVertexInputStateCreateInfo::default();
            let ia = vk::PipelineInputAssemblyStateCreateInfo::default().topology(if strip { vk::PrimitiveTopology::TRIANGLE_STRIP } else { vk::PrimitiveTopology::TRIANGLE_LIST });
            let vp = vk::PipelineViewportStateCreateInfo::default().viewport_count(1).scissor_count(1);
            let rs = vk::PipelineRasterizationStateCreateInfo::default().line_width(1.0).cull_mode(vk::CullModeFlags::NONE).depth_bias_enable(depth && colors.is_empty()).depth_bias_constant_factor(1.5).depth_bias_slope_factor(2.0);
            let ms = vk::PipelineMultisampleStateCreateInfo::default().rasterization_samples(vk::SampleCountFlags::TYPE_1);
            let ds = vk::PipelineDepthStencilStateCreateInfo::default().depth_test_enable(depth).depth_write_enable(depth).depth_compare_op(vk::CompareOp::LESS_OR_EQUAL);
            let att: Vec<_> = colors
                .iter()
                .map(|_| {
                    vk::PipelineColorBlendAttachmentState::default()
                        .color_write_mask(vk::ColorComponentFlags::RGBA)
                        .blend_enable(blend)
                        .src_color_blend_factor(vk::BlendFactor::ONE)
                        .dst_color_blend_factor(vk::BlendFactor::ONE_MINUS_SRC_ALPHA)
                        .src_alpha_blend_factor(vk::BlendFactor::ONE)
                        .dst_alpha_blend_factor(vk::BlendFactor::ONE_MINUS_SRC_ALPHA)
                })
                .collect();
            let cb = vk::PipelineColorBlendStateCreateInfo::default().attachments(&att);
            let dy = vk::PipelineDynamicStateCreateInfo::default().dynamic_states(&[vk::DynamicState::VIEWPORT, vk::DynamicState::SCISSOR]);
            let mut rend = vk::PipelineRenderingCreateInfo::default().color_attachment_formats(colors);
            if depth {
                rend = rend.depth_attachment_format(vk::Format::D32_SFLOAT);
            }
            let info = vk::GraphicsPipelineCreateInfo::default().stages(&stages).vertex_input_state(&vi).input_assembly_state(&ia).viewport_state(&vp).rasterization_state(&rs).multisample_state(&ms).depth_stencil_state(&ds).color_blend_state(&cb).dynamic_state(&dy).layout(self.layout).push_next(&mut rend);
            let p = self.dev.create_graphics_pipelines(vk::PipelineCache::null(), &[info], None).expect("a program for the card")[0];
            self.dev.destroy_shader_module(v, None);
            if let Some(f) = f {
                self.dev.destroy_shader_module(f, None);
            }
            p
        }
    }
    pub fn push<T: bytemuck::NoUninit>(&self, c: vk::CommandBuffer, data: &T) {
        unsafe { self.dev.cmd_push_constants(c, self.layout, vk::ShaderStageFlags::ALL, 0, bytemuck::bytes_of(data)) }
    }
    pub fn bind(&self, c: vk::CommandBuffer) {
        for p in [vk::PipelineBindPoint::GRAPHICS, vk::PipelineBindPoint::COMPUTE] {
            unsafe { self.dev.cmd_bind_descriptor_sets(c, p, self.layout, 0, &[self.set], &[]) }
        }
    }
    pub fn dispatch<T: bytemuck::NoUninit>(&self, c: vk::CommandBuffer, p: vk::Pipeline, data: &T, x: u32, y: u32, z: u32) {
        unsafe {
            self.dev.cmd_bind_pipeline(c, vk::PipelineBindPoint::COMPUTE, p);
            self.push(c, data);
            self.dev.cmd_dispatch(c, x, y, z);
        }
    }
    /// Starts drawing into pictures. `None` keeps what is there, a color clears it first.
    pub fn begin(&self, c: vk::CommandBuffer, colors: &[(vk::ImageView, Option<[f32; 4]>)], depth: Option<&Image>, w: u32, h: u32) {
        unsafe {
            let att: Vec<_> = colors
                .iter()
                .map(|(v, clear)| {
                    vk::RenderingAttachmentInfo::default()
                        .image_view(*v)
                        .image_layout(vk::ImageLayout::GENERAL)
                        .load_op(if clear.is_some() { vk::AttachmentLoadOp::CLEAR } else { vk::AttachmentLoadOp::LOAD })
                        .store_op(vk::AttachmentStoreOp::STORE)
                        .clear_value(vk::ClearValue { color: vk::ClearColorValue { float32: clear.unwrap_or_default() } })
                })
                .collect();
            let d = depth.map(|d| vk::RenderingAttachmentInfo::default().image_view(d.view).image_layout(vk::ImageLayout::GENERAL).load_op(vk::AttachmentLoadOp::CLEAR).store_op(vk::AttachmentStoreOp::STORE).clear_value(vk::ClearValue { depth_stencil: vk::ClearDepthStencilValue { depth: 1.0, stencil: 0 } }));
            let area = vk::Rect2D { offset: Default::default(), extent: vk::Extent2D { width: w, height: h } };
            let mut info = vk::RenderingInfo::default().render_area(area).layer_count(1).color_attachments(&att);
            if let Some(d) = &d {
                info = info.depth_attachment(d);
            }
            self.dev.cmd_begin_rendering(c, &info);
            // Up is up, as on paper.
            self.dev.cmd_set_viewport(c, 0, &[vk::Viewport { x: 0.0, y: h as f32, width: w as f32, height: -(h as f32), min_depth: 0.0, max_depth: 1.0 }]);
            self.dev.cmd_set_scissor(c, 0, &[area]);
        }
    }

    // --- Ray structures ---
    fn accel(self: &G, kind: vk::AccelerationStructureTypeKHR, size: vk::AccelerationStructureBuildSizesInfoKHR) -> Accel {
        let r = self.rays.as_ref().unwrap();
        let store = self.buffer(size.acceleration_structure_size, vk::BufferUsageFlags::ACCELERATION_STRUCTURE_STORAGE_KHR, false);
        let scratch = self.buffer(size.build_scratch_size.max(size.update_scratch_size) + r.scratch_align, vk::BufferUsageFlags::empty(), false);
        unsafe {
            let raw = r.accel.create_acceleration_structure(&vk::AccelerationStructureCreateInfoKHR::default().buffer(store.raw).size(size.acceleration_structure_size).ty(kind), None).unwrap();
            let at = r.accel.get_acceleration_structure_device_address(&vk::AccelerationStructureDeviceAddressInfoKHR::default().acceleration_structure(raw));
            Accel { gpu: self.clone(), raw, at, _store: store, scratch, built: false }
        }
    }
    /// Builds the structure of one mesh, or adjusts it when only its points have moved.
    #[allow(clippy::too_many_arguments)]
    pub fn mesh_accel(self: &G, c: vk::CommandBuffer, old: &mut Option<Accel>, points: u64, count: u32, stride: u64, indices: u64, tris: u32, moving: bool) {
        let r = self.rays.as_ref().unwrap();
        let data = vk::AccelerationStructureGeometryTrianglesDataKHR::default()
            .vertex_format(vk::Format::R32G32B32_SFLOAT)
            .vertex_data(vk::DeviceOrHostAddressConstKHR { device_address: points })
            .vertex_stride(stride)
            .max_vertex(count.saturating_sub(1))
            .index_type(vk::IndexType::UINT32)
            .index_data(vk::DeviceOrHostAddressConstKHR { device_address: indices });
        let g = [vk::AccelerationStructureGeometryKHR::default().geometry_type(vk::GeometryTypeKHR::TRIANGLES).flags(vk::GeometryFlagsKHR::OPAQUE).geometry(vk::AccelerationStructureGeometryDataKHR { triangles: data })];
        let flags = if moving { vk::BuildAccelerationStructureFlagsKHR::ALLOW_UPDATE | vk::BuildAccelerationStructureFlagsKHR::PREFER_FAST_BUILD } else { vk::BuildAccelerationStructureFlagsKHR::PREFER_FAST_TRACE };
        let mut info = vk::AccelerationStructureBuildGeometryInfoKHR::default().ty(vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL).flags(flags).geometries(&g);
        unsafe {
            if old.is_none() {
                let mut size = vk::AccelerationStructureBuildSizesInfoKHR::default();
                r.accel.get_acceleration_structure_build_sizes(vk::AccelerationStructureBuildTypeKHR::DEVICE, &info, &[tris], &mut size);
                *old = Some(self.accel(vk::AccelerationStructureTypeKHR::BOTTOM_LEVEL, size));
            }
            let a = old.as_mut().unwrap();
            info.mode = if a.built { vk::BuildAccelerationStructureModeKHR::UPDATE } else { vk::BuildAccelerationStructureModeKHR::BUILD };
            info.src_acceleration_structure = if a.built { a.raw } else { vk::AccelerationStructureKHR::null() };
            info.dst_acceleration_structure = a.raw;
            info.scratch_data = vk::DeviceOrHostAddressKHR { device_address: a.scratch.at.next_multiple_of(r.scratch_align) };
            a.built = true;
            let range = [vk::AccelerationStructureBuildRangeInfoKHR { primitive_count: tris, ..Default::default() }];
            r.accel.cmd_build_acceleration_structures(c, &[info], &[&range]);
        }
    }
    /// Builds the structure of the whole scene from `count` instances, and puts it at place `frame` for programs.
    pub fn scene_accel(self: &G, c: vk::CommandBuffer, old: &mut Option<Accel>, instances: u64, count: u32, most: u32, frame: u32) {
        let r = self.rays.as_ref().unwrap();
        let data = vk::AccelerationStructureGeometryInstancesDataKHR::default().data(vk::DeviceOrHostAddressConstKHR { device_address: instances });
        let g = [vk::AccelerationStructureGeometryKHR::default().geometry_type(vk::GeometryTypeKHR::INSTANCES).geometry(vk::AccelerationStructureGeometryDataKHR { instances: data })];
        let mut info = vk::AccelerationStructureBuildGeometryInfoKHR::default().ty(vk::AccelerationStructureTypeKHR::TOP_LEVEL).flags(vk::BuildAccelerationStructureFlagsKHR::PREFER_FAST_BUILD).mode(vk::BuildAccelerationStructureModeKHR::BUILD).geometries(&g);
        unsafe {
            if old.is_none() {
                let mut size = vk::AccelerationStructureBuildSizesInfoKHR::default();
                r.accel.get_acceleration_structure_build_sizes(vk::AccelerationStructureBuildTypeKHR::DEVICE, &info, &[most], &mut size);
                let a = self.accel(vk::AccelerationStructureTypeKHR::TOP_LEVEL, size);
                let raw = [a.raw];
                let mut w = vk::WriteDescriptorSetAccelerationStructureKHR::default().acceleration_structures(&raw);
                let mut write = vk::WriteDescriptorSet::default().dst_set(self.set).dst_binding(2).dst_array_element(frame).descriptor_type(vk::DescriptorType::ACCELERATION_STRUCTURE_KHR).push_next(&mut w);
                write.descriptor_count = 1;
                self.dev.update_descriptor_sets(&[write], &[]);
                *old = Some(a);
            }
            let a = old.as_ref().unwrap();
            info.dst_acceleration_structure = a.raw;
            info.scratch_data = vk::DeviceOrHostAddressKHR { device_address: a.scratch.at.next_multiple_of(r.scratch_align) };
            let range = [vk::AccelerationStructureBuildRangeInfoKHR { primitive_count: count, ..Default::default() }];
            r.accel.cmd_build_acceleration_structures(c, &[info], &[&range]);
        }
    }
    pub fn idle(&self) {
        unsafe { self.dev.device_wait_idle().ok() };
    }
}

/// The pictures of the window.
pub struct Swap {
    pub raw: vk::SwapchainKHR,
    pub images: Vec<(vk::Image, vk::ImageView)>,
    pub w: u32,
    pub h: u32,
    pub format: vk::Format,
}
impl Swap {
    pub fn new(g: &Gpu, w: u32, h: u32, sync: bool, old: Option<Swap>) -> Option<Swap> {
        unsafe {
            let (s, raw) = g.surface.as_ref().unwrap();
            let caps = s.get_physical_device_surface_capabilities(g.phys, *raw).ok()?;
            let formats = s.get_physical_device_surface_formats(g.phys, *raw).ok()?;
            let f = formats.iter().find(|f| matches!(f.format, vk::Format::B8G8R8A8_UNORM | vk::Format::R8G8B8A8_UNORM)).copied().unwrap_or(formats[0]);
            let modes = s.get_physical_device_surface_present_modes(g.phys, *raw).ok()?;
            let free = [vk::PresentModeKHR::MAILBOX, vk::PresentModeKHR::IMMEDIATE].into_iter().find(|m| modes.contains(m));
            let extent = if caps.current_extent.width != u32::MAX { caps.current_extent } else { vk::Extent2D { width: w, height: h } };
            if extent.width == 0 || extent.height == 0 {
                return old;
            }
            let count = (caps.min_image_count + 1).min(if caps.max_image_count == 0 { u32::MAX } else { caps.max_image_count });
            let info = vk::SwapchainCreateInfoKHR::default()
                .surface(*raw)
                .min_image_count(count)
                .image_format(f.format)
                .image_color_space(f.color_space)
                .image_extent(extent)
                .image_array_layers(1)
                .image_usage(vk::ImageUsageFlags::COLOR_ATTACHMENT)
                .pre_transform(caps.current_transform)
                .composite_alpha(vk::CompositeAlphaFlagsKHR::OPAQUE)
                .present_mode(if sync { vk::PresentModeKHR::FIFO } else { free.unwrap_or(vk::PresentModeKHR::FIFO) })
                .clipped(true)
                .old_swapchain(old.as_ref().map_or(vk::SwapchainKHR::null(), |o| o.raw));
            let raw = g.swap.create_swapchain(&info, None).ok()?;
            if let Some(o) = old {
                o.free(g);
            }
            let images = g
                .swap
                .get_swapchain_images(raw)
                .ok()?
                .into_iter()
                .map(|i| {
                    let range = vk::ImageSubresourceRange { aspect_mask: vk::ImageAspectFlags::COLOR, level_count: 1, layer_count: 1, ..Default::default() };
                    (i, g.dev.create_image_view(&vk::ImageViewCreateInfo::default().image(i).view_type(vk::ImageViewType::TYPE_2D).format(f.format).subresource_range(range), None).unwrap())
                })
                .collect();
            Some(Swap { raw, images, w: extent.width, h: extent.height, format: f.format })
        }
    }
    pub fn free(self, g: &Gpu) {
        unsafe {
            g.idle();
            self.images.iter().for_each(|(_, v)| g.dev.destroy_image_view(*v, None));
            g.swap.destroy_swapchain(self.raw, None);
        }
    }
}
