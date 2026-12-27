from uuid import uuid4

from hyperapp.boot.htypes import tString, tInt, TList, TRecord
from hyperapp.boot.dict_decoder import NamedPairsDictDecoder
from hyperapp.boot.dict_encoder import NamedPairsDictEncoder


def test_named_pair():
    encoder = NamedPairsDictEncoder()
    decoder = NamedPairsDictDecoder()
    value_t = TRecord(str(uuid4()), 'value', {
        'an_int': tInt,
        })
    field_t = TRecord(str(uuid4()), 'field', {
        'key': tString,
        'value': value_t,
        })
    t = TRecord(str(uuid4()), 'root', {
        'fields': TList(field_t),
        })
    data = {
        'fields': {
            'first': {
                'an_int': 111,
                },
            'second': {
                'an_int': 222,
                },
            },
        }
    value = decoder.decode_dict(data, t)
    decoded_data = encoder.encode_dict(value, t)
    assert decoded_data == data
