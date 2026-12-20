from . import (
    builtin_record,
    TList,
    tString,
    ref_t,
    )


import_rec_t = builtin_record('import_rec', {
    'full_name': tString,
    'resource': ref_t,
    })

imports_t = builtin_record('imports', {
    'pyobj': TList(import_rec_t),
    'raw': TList(import_rec_t),
    })

python_module_t = builtin_record('python_module', {
    'module_name': tString,
    'source': tString,
    'imports': imports_t,
    })

import_rec_def_t = builtin_record('import_rec_def', {
    'full_name': tString,
    'resource': tString,
    })

imports_def_t = builtin_record('imports_def', {
    'pyobj': TList(import_rec_def_t),
    'raw': TList(import_rec_def_t),
    })

python_module_def_t = builtin_record('python_module_def', {
    'module_name': tString,
    'file_name': tString,
    'imports': imports_def_t,
    })
