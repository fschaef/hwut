--- the example, as section 0 shows it ---
    #  A comment runs to the line's end; so does one after '//'.    H-13
    variants [ @OS [ LINUX, WINDOWS, MACOS, BSD ] ]   # declared    H-70

    given {                      # named below, never in the tree   H-43
        root:     "/opt/rig"
        vga_base: 0x4000_0000
    }

    title:   "probe"             # a string carries quotes          H-14
    retries: 3                   # an integer, 64-bit signed        H-32
    ratio:   -0.5                # a float (a double)               H-27
    verbose: true                # 'true' or 'false', and no more   H-18
    owner:   null                # nothing is spelt 'null'          H-17

    log_dir:   $"{root}/log"     # a template: strings filled in    H-21
    adr_hsync: !{ {vga_base} + 0x10 }    # an expression: integers  H-37

    base:  ["-Wall", "-O2"]      # a list: ',' or the line's end    H-10
    flags: ~[ {base}, "-c" ]     # a list relation: lists joined    H-76

    tool {                       # an object                        H-6
        exe:   "rig"
        shell: "sh"
        @OS.WINDOWS { exe: $"{exe}.exe" }   # special there         H-71
        @OS.BSD     { shell: "csh" }
        @OS.MACOS : @OS.BSD { }  # reads as BSD does                H-77
    }
    tool.timeout_sec: 30         # a path: a further member         H-9

    port [ name, baud ] {        # a folded table: keys once        H-85
        console: [ "ttyS0", 115200 ]
        debug:   [ "ttyS1", 9600   ]
    }

    note: """
        A text of several lines stands
        between three double quotes.
        """                      # a text of several lines          H-16

--- read for no variant ---
    title              'probe'
    retries            3
    ratio              -0.5
    verbose            True
    owner              None
    log_dir            '/opt/rig/log'
    adr_hsync          1073741840
    base               ['-Wall', '-O2']
    flags              ['-Wall', '-O2', '-c']
    tool               {'exe': 'rig', 'shell': 'sh', 'timeout_sec': 30}
    port               {'console': {'name': 'ttyS0', 'baud': 115200}, 'debug': {'name': 'ttyS1', 'baud': 9600}}
    note               'A text of several lines stands\nbetween three double quotes.'
    triggered: none
    faults: 0

--- read for OS.LINUX ---
    title              'probe'
    retries            3
    ratio              -0.5
    verbose            True
    owner              None
    log_dir            '/opt/rig/log'
    adr_hsync          1073741840
    base               ['-Wall', '-O2']
    flags              ['-Wall', '-O2', '-c']
    tool               {'exe': 'rig', 'shell': 'sh', 'timeout_sec': 30}
    port               {'console': {'name': 'ttyS0', 'baud': 115200}, 'debug': {'name': 'ttyS1', 'baud': 9600}}
    note               'A text of several lines stands\nbetween three double quotes.'
    triggered: none
    faults: 0

--- read for OS.WINDOWS ---
    title              'probe'
    retries            3
    ratio              -0.5
    verbose            True
    owner              None
    log_dir            '/opt/rig/log'
    adr_hsync          1073741840
    base               ['-Wall', '-O2']
    flags              ['-Wall', '-O2', '-c']
    tool               {'exe': 'rig.exe', 'shell': 'sh', 'timeout_sec': 30}
    port               {'console': {'name': 'ttyS0', 'baud': 115200}, 'debug': {'name': 'ttyS1', 'baud': 9600}}
    note               'A text of several lines stands\nbetween three double quotes.'
    triggered: OS.WINDOWS
    faults: 0

--- read for OS.MACOS ---
    title              'probe'
    retries            3
    ratio              -0.5
    verbose            True
    owner              None
    log_dir            '/opt/rig/log'
    adr_hsync          1073741840
    base               ['-Wall', '-O2']
    flags              ['-Wall', '-O2', '-c']
    tool               {'exe': 'rig', 'shell': 'csh', 'timeout_sec': 30}
    port               {'console': {'name': 'ttyS0', 'baud': 115200}, 'debug': {'name': 'ttyS1', 'baud': 9600}}
    note               'A text of several lines stands\nbetween three double quotes.'
    triggered: OS.MACOS
    faults: 0

--- read for OS.BSD ---
    title              'probe'
    retries            3
    ratio              -0.5
    verbose            True
    owner              None
    log_dir            '/opt/rig/log'
    adr_hsync          1073741840
    base               ['-Wall', '-O2']
    flags              ['-Wall', '-O2', '-c']
    tool               {'exe': 'rig', 'shell': 'csh', 'timeout_sec': 30}
    port               {'console': {'name': 'ttyS0', 'baud': 115200}, 'debug': {'name': 'ttyS1', 'baud': 9600}}
    note               'A text of several lines stands\nbetween three double quotes.'
    triggered: OS.BSD
    faults: 0
<hwut-end>
