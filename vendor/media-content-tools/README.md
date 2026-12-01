# Media content tools
Python tools for simplifying handling of content in SMP

Either use as a library:
```
# Supports files
with open('content.json') as json_file:
    parsed = parser.load(json_file)
    print(parsed)

> {"lifetime": 1, "content": ...., "section": "cc504b54-5975-4c40-9c2d-309737e62f49"}

# ...and strings:
with '{"id": ...[JSON goes here]...}' as json_string:
    parsed = parser.load(json_string)
    print(parsed)

> {"lifetime": 1, "content": ...., "section": "cc504b54-5975-4c40-9c2d-309737e62f49"}
```

...or as script:
```
parse_media_content abcd.json           # Writes to STDOUT
parse_media_content abcd efgh           # Writes a dir to another dir
parse_media_content abcd efgh.json      # Writes a dir to a single file, one json object per line
```
See help for more info:
```
$ parse_media_content --help
usage: parse_media_content [-h] [-o OUTPUT] input

Tool for easy extraction of Schibsted media text content

positional arguments:
  input                         path to input file or directory

optional arguments:
  -h, --help                    show this help message and exit
  -o OUTPUT, --output OUTPUT    path to output file or directory (optional, defaults to STDOUT)
```

**NOTE** if you import `media_content_tools` after you have already import `ssl` will lead to a RecursionError (see https://github.com/gevent/gevent/issues/1016)
