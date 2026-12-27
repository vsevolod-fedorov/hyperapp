from .htypes import tString, tBinary, TList
from .declared import builtin_record, ref_t


capsule_t = builtin_record('capsule', {
    'type_ref': ref_t,
    'encoding': tString,  # used for both encoded_object and making ref to this capsule
    'encoded_object': tBinary,
    })

bundle_t = builtin_record('bundle', {
    'root': ref_t,
    'associations': TList(ref_t),
    'capsule_list': TList(capsule_t),
    })
