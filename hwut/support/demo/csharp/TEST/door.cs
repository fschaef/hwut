/* @hwut {
 *     title:   "Demo: a door's state machine, watched by a pype"
 *     tools:   ["dev.dotnet"]
 *     build   { framework: "make", target: "%.exe" }
 *     execute: "%( dev.sh ./%.exe %{choice} )"
 *     pype:    "door.pype"
 *     choices {
 *         kept   { requirements: ["$p", "$p.pype.fsm_law_kept"] }
 *         broken { requirements: ["$p", "$p.pype.fsm_law_broken"] }
 *     }
 * }
 * ______________________________________________________________________________
 * A DOOR CONTROLLER THAT REPORTS WHAT IT DOES -- and a model that says what it
 * may do.
 *
 * The application prints its log as it happens: noise, and a line 'door:
 * <event>' for each thing the door does. It prints no '<hwut-end>': the
 * header names 'door.pype', which stands between it and the comparison and
 * closes the stream at '<eof>'.
 *
 * 'door.pype' parses the log and fires every event into a state machine
 * ('hwut_fsm' -- the pype's, in Python, whatever language the door is
 * written in):
 *
 *     closed ---( open )---> open ---( close )---> closed
 *     closed ---( lock )---> locked ---( unlock )---> closed
 *     open   ---( slam )---> jammed          # forbidden
 *
 * kept     the door does what the model allows; the report shows which
 *          transitions were taken and which not, and 'ended in closed'.
 * broken   the controller locks an open door, slams it into a jam and
 *          tries to unlock it: each surprise is ONE 'BREACH' line in the
 *          output, the jam included, and the end outside the final states
 *          is one more. The GOOD file holds them and a run that stops
 *          breaching -- or breaches differently -- shows up as a difference.
 *
 * Both choices pass on every run: what they print does not depend on time.
 * ______________________________________________________________________________
 */
using System;
using System.Collections.Generic;

static class Door
{
    static readonly SortedDictionary<string, string[]> STORY_DB = new(StringComparer.Ordinal)
    {
        ["kept"]   = ["open", "close", "lock", "unlock", "open", "close"],
        ["broken"] = ["open", "lock", "slam", "unlock"],
    };

    /// RETURN: int, 0 -- the log of the door for the choice, printed; 1, where
    ///         none was named.
    static int Main(string[] args)
    {
        if (args.Length != 1 || !STORY_DB.TryGetValue(args[0], out string[] story))
        {
            Console.WriteLine("error: a choice is required: " + string.Join(", ", STORY_DB.Keys));
            return 1;
        }
        Console.WriteLine("controller 2.1 up");
        for (int i = 0; i < story.Length; ++i)
        {
            Console.WriteLine($"tick {i + 1}: sensors read");
            Console.WriteLine($"door: {story[i]}");
        }
        Console.WriteLine("controller down");
        return 0;
    }
}
