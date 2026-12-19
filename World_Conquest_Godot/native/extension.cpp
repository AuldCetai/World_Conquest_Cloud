#include "vendor/gdextension_interface.h"
#include "simulation.hpp"
#include "map_transport.hpp"
#include "sim_cpu.hpp"

#include <atomic>
#include <chrono>
#include <exception>
#include <future>
#include <mutex>
#include <string>
#include <utility>

namespace {
constexpr auto STRING = GDEXTENSION_VARIANT_TYPE_STRING;
struct alignas(16) Storage { unsigned char data[64]{}; };

GDExtensionInterfaceGetProcAddress lookup;
GDExtensionClassLibraryPtr library;
GDExtensionInterfaceStringNameNewWithLatin1Chars make_name;
GDExtensionInterfaceStringNewWithUtf8CharsAndLen make_string;
GDExtensionInterfaceStringToUtf8Chars string_to_utf8;
GDExtensionInterfaceVariantGetType variant_type;
GDExtensionInterfaceVariantNewNil make_nil;
GDExtensionTypeFromVariantConstructorFunc unpack_string;
GDExtensionVariantFromTypeConstructorFunc pack_string;
GDExtensionPtrDestructor drop_name, drop_string;
wc::Simulation campaign;
wc::MapTransport map_transport;
std::mutex request_mutex;
std::future<std::string> pending_advance;
std::atomic_bool cancel_advance{false};

template <typename T>
T api(const char* label) { return reinterpret_cast<T>(lookup(label)); }

struct Name : Storage {
    explicit Name(const char* text) { make_name(this, text, false); }
    ~Name() { drop_name(this); }
};

std::string error_response(const std::exception& error) {
    return wc::json{{"ok", false}, {"message", error.what()}}.dump(-1, ' ', false, wc::json::error_handler_t::replace);
}

std::string advance_on_worker(const wc::json& request) {
    try {
        return map_transport.encode(campaign.request(request, &cancel_advance), request);
    } catch (const std::exception& error) {
        return error_response(error);
    }
}

std::string dispatch(const void* input) {
    try {
        const auto size = string_to_utf8(input, nullptr, 0);
        if (size <= 0 || size > 64 * 1024 * 1024) return R"({"ok":false,"message":"Invalid request size."})";
        std::string utf8(static_cast<std::size_t>(size), '\0');
        string_to_utf8(input, utf8.data(), size);
        auto request = wc::json::parse(utf8);
        const auto command = request.at("command").get<std::string>();
        const std::scoped_lock lock(request_mutex);
        if (command == "poll_advance") {
            if (!pending_advance.valid()) return R"({"ok":false,"message":"No day is being advanced."})";
            if (pending_advance.wait_for(std::chrono::seconds(0)) != std::future_status::ready)
                return R"({"ok":true,"pending":true})";
            return pending_advance.get();
        }
        if (command == "cancel_advance") {
            cancel_advance.store(true, std::memory_order_relaxed);
            return R"({"ok":true})";
        }
        if (pending_advance.valid()) return R"({"ok":false,"message":"The campaign is advancing."})";
        if (command == "start" || command == "load") map_transport.reset();
        if (command == "save") return campaign.save_text();
        if (command == "advance_background") {
            request["command"] = "advance";
            cancel_advance.store(false, std::memory_order_relaxed);
            pending_advance = std::async(std::launch::async, advance_on_worker, std::move(request));
            return R"({"ok":true})";
        }
        auto reply = campaign.request(request);
        if (request.value("prime_map", false) || (command == "event" && request.contains("map_base")))
            return map_transport.encode(std::move(reply), request);
        return reply.dump();
    } catch (const std::exception& error) {
        return error_response(error);
    }
}

void request_variant(void*, GDExtensionClassInstancePtr, const GDExtensionConstVariantPtr* args,
                     GDExtensionInt count, GDExtensionVariantPtr result, GDExtensionCallError* error) {
    if (count != 1 || variant_type(args[0]) != STRING) {
        error->error = count < 1 ? GDEXTENSION_CALL_ERROR_TOO_FEW_ARGUMENTS :
            count > 1 ? GDEXTENSION_CALL_ERROR_TOO_MANY_ARGUMENTS : GDEXTENSION_CALL_ERROR_INVALID_ARGUMENT;
        error->argument = 0;
        error->expected = count == 1 ? STRING : 1;
        make_nil(result);
        return;
    }
    Storage input, output;
    unpack_string(&input, const_cast<void*>(args[0]));
    const auto response = dispatch(&input);
    drop_string(&input);
    make_string(&output, response.data(), static_cast<GDExtensionInt>(response.size()));
    pack_string(result, &output);
    drop_string(&output);
    error->error = GDEXTENSION_CALL_OK;
}

void request_typed(void*, GDExtensionClassInstancePtr, const GDExtensionConstTypePtr* args, GDExtensionTypePtr result) {
    const auto response = dispatch(args[0]);
    make_string(result, response.data(), static_cast<GDExtensionInt>(response.size()));
}

void free_unused(void*, GDExtensionClassInstancePtr) {}

void initialize(void*, GDExtensionInitializationLevel level) {
    if (level != GDEXTENSION_INITIALIZATION_SCENE) return;
    wc::sim_jobs::start(wc::sim_jobs::detect());
    make_name = api<GDExtensionInterfaceStringNameNewWithLatin1Chars>("string_name_new_with_latin1_chars");
    make_string = api<GDExtensionInterfaceStringNewWithUtf8CharsAndLen>("string_new_with_utf8_chars_and_len");
    string_to_utf8 = api<GDExtensionInterfaceStringToUtf8Chars>("string_to_utf8_chars");
    variant_type = api<GDExtensionInterfaceVariantGetType>("variant_get_type");
    make_nil = api<GDExtensionInterfaceVariantNewNil>("variant_new_nil");
    unpack_string = api<GDExtensionInterfaceGetVariantToTypeConstructor>("get_variant_to_type_constructor")(STRING);
    pack_string = api<GDExtensionInterfaceGetVariantFromTypeConstructor>("get_variant_from_type_constructor")(STRING);
    auto get_destructor = api<GDExtensionInterfaceVariantGetPtrDestructor>("variant_get_ptr_destructor");
    drop_string = get_destructor(STRING);
    drop_name = get_destructor(GDEXTENSION_VARIANT_TYPE_STRING_NAME);

    Name name("WorldConquestNative"), parent("Object"), request("request_json"), arg("request"), empty("");
    GDExtensionClassCreationInfo6 creation{};
    creation.is_abstract = true;
    creation.is_exposed = true;
    creation.free_instance_func = free_unused;
    api<GDExtensionInterfaceClassdbRegisterExtensionClass6>("classdb_register_extension_class6")(
        library, &name, &parent, &creation);

    Storage hint;
    make_string(&hint, "", 0);
    GDExtensionPropertyInfo input{STRING, &arg, &empty, 0, &hint, 6};
    GDExtensionPropertyInfo output{STRING, &empty, &empty, 0, &hint, 6};
    GDExtensionClassMethodArgumentMetadata metadata{};
    GDExtensionClassMethodInfo method{};
    method.name = &request;
    method.call_func = request_variant;
    method.ptrcall_func = request_typed;
    method.method_flags = GDEXTENSION_METHOD_FLAG_NORMAL | GDEXTENSION_METHOD_FLAG_STATIC;
    method.argument_count = 1;
    method.arguments_info = &input;
    method.arguments_metadata = &metadata;
    method.has_return_value = true;
    method.return_value_info = &output;
    api<GDExtensionInterfaceClassdbRegisterExtensionClassMethod>("classdb_register_extension_class_method")(
        library, &name, &method);
    drop_string(&hint);
}

void deinitialize(void*, GDExtensionInitializationLevel level) {
    if (level != GDEXTENSION_INITIALIZATION_SCENE) return;
    if (pending_advance.valid()) {
        cancel_advance.store(true, std::memory_order_relaxed);
        pending_advance.wait();
        pending_advance = {};
    }
    wc::sim_jobs::shutdown();
    Name name("WorldConquestNative");
    api<GDExtensionInterfaceClassdbUnregisterExtensionClass>("classdb_unregister_extension_class")(library, &name);
}
} // namespace

extern "C" __declspec(dllexport) GDExtensionBool world_conquest_extension_init(
    GDExtensionInterfaceGetProcAddress proc, GDExtensionClassLibraryPtr lib, GDExtensionInitialization* init) {
    lookup = proc;
    library = lib;
    init->minimum_initialization_level = GDEXTENSION_INITIALIZATION_SCENE;
    init->initialize = initialize;
    init->deinitialize = deinitialize;
    init->userdata = nullptr;
    return true;
}
