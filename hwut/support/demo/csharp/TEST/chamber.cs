/* @hwut {
 *     title:     "Demo: a climate chamber's step response -- regions, units, a string law"
 *     tools:     ["dev.dotnet"]
 *     build     { framework: "make", target: "%.exe" }
 *     execute:   "%( dev.sh ./%.exe %{choice} )"
 *     tolerance { constraints: ["overshoot <= 0.5 K",
 *                                "settle <= 4 min",
 *                                "verdict == 'settled'"] }
 *     choices {
 *         heat { requirements: ["$p.region.verbatim", "$p.region.table", "$p.region.point_cloud",
 *                            "$p.region.ignore", "$p.pype.laws_in_units", "$p.compare.string_binding",
 *                            "$p.compare.test_level_tolerance", "$p.conf.annotation_lines"] }
 *         cool { requirements: ["$p.region.verbatim", "$p.region.table", "$p.region.point_cloud",
 *                            "$p.region.ignore", "$p.pype.laws_in_units", "$p.compare.string_binding",
 *                            "$p.compare.test_level_tolerance", "$p.conf.annotation_lines"] }
 *     }
 * }
 * ______________________________________________________________________________
 * SUBJECT  a climate chamber driven from one temperature to another by a PI
 *          controller: its configuration, its sensors at the end, its step
 *          response, and the three numbers its requirement names.
 * REQUIREMENT  The chamber reaches the setpoint within 4 minutes, overshoots
 *              it by no more than 0.5 K, and reports itself 'settled'.
 *
 * The seed is fixed (4711): the sensors are noisy, the four sensor
 * rows come out in a different order, the calibration stamps are today's.
 * Both choices pass on every run anyway; each part of the output says how:
 *
 * '##' lines     notes for the reader. The comparison skips them on both
 *                sides, anywhere -- even inside a region.
 *
 * verbatim       '##! verbatim' ... '####': the configuration as loaded. It is
 *                YAML, where indentation is meaning, so nothing is tolerated:
 *                no whitespace folding, no numeric band.
 *
 * table          '##! table key=0 ignore=1 numeric={2:0.0005}': one row per
 *                sensor, matched by its NAME (column 0) whatever the order;
 *                column 1, the calibration stamp, is not compared; column 2,
 *                the reading in K, within 0.05 %.
 *
 * point-cloud    '##! point-cloud limit=0.5 constraint={...}': the step
 *                response as points (t, T). Every point lies within 0.5 of a
 *                point of the GOOD file ('limit'), AND every point keeps the
 *                envelope stated in the region ('constraint') -- the GOOD's
 *                points, too, so a GOOD that breaks its envelope is refused.
 *
 * ignore         '##! ignore': a picture for the human eye. One noisy sample
 *                moves a star; the picture's presence is compared, its
 *                contents are not.
 *
 * units          '((settle: 150 s))' is a quantity; the law says 'settle <= 4
 *                min' and the comparison converts. A temperature DIFFERENCE is
 *                printed in K, never in degC (an offset unit).
 *
 * string law     '((verdict: "settled"))' binds a string; 'verdict ==
 *                'settled'' judges it.
 *
 * test-level     the three laws stand ONCE, in the header's own 'tolerance',
 * tolerance      and hold for both choices.
 *
 * CHOICES  heat  20 degC -> 40 degC.
 *          cool  40 degC -> 20 degC.
 * ______________________________________________________________________________
 */
using System;
using System.Collections.Generic;
using System.Linq;

static class Chamber
{
    const double DT_S         = 1.0;     // simulation step
    const double DURATION_S   = 400;     // simulated time
    const double SAMPLE_S     = 20;      // one point of the cloud every 20 s
    const double BAND_K       = 0.3;     // 'settled' = within 0.3 K of the setpoint
    const double NOISE_K      = 0.02;    // sensor noise, one sigma
    const double TAU_S        = 300.0;   // the plant
    const double RATE_K_PER_S = 0.15;
    const double KP           = 0.6;     // the controller
    const double KI           = 0.01;

    static readonly string CONFIG_TEXT = $"""
        chamber:
          plant:
            time_constant_s: {TAU_S:0}
            heater_rate_K_per_s: {RATE_K_PER_S}
          controller:
            kind: PI
            kp: {KP}
            ki: {KI}
            output: [-1.0, 1.0]
          sensors: [top, middle, bottom, door]
        """;

    //  Offset of each sensor against the air in the middle of the chamber.
    static readonly (string name, double offset)[] SENSOR_OFFSET = [("top", +0.10), ("middle", 0.00), ("bottom", -0.10), ("door", -0.40)];

    /// RETURN: double, drawn from the normal distribution (0, NOISE_K).
    static double Noise(Random rng) =>
        NOISE_K * Math.Sqrt(-2.0 * Math.Log(1.0 - rng.NextDouble())) * Math.Cos(2.0 * Math.PI * rng.NextDouble());

    /// RETURN: List<(double t, double y)>, (t_s, measured_C), one sample per
    ///         simulation step, of the chamber driven from 'startC' to
    ///         'setpointC' by the PI controller of CONFIG_TEXT, with sensor
    ///         noise drawn from 'rng'.
    static List<(double t, double y)> StepResponse(double startC, double setpointC, Random rng)
    {
        const double AMBIENT_C = 20.0;
        double temp = startC, integral = 0.0;
        var sampleList = new List<(double t, double y)>();
        for (double t = 0.0; t <= DURATION_S; t += DT_S)
        {
            double measured = temp + Noise(rng);
            sampleList.Add((t, measured));
            double error  = setpointC - measured;
            double output = KP * error + KI * integral;
            if (-1.0 < output && output < 1.0)          // anti-windup: integrate
                integral += error * DT_S;               // only while unsaturated
            temp += DT_S * ((AMBIENT_C - temp) / TAU_S + RATE_K_PER_S * Math.Clamp(output, -1.0, 1.0));
        }
        return sampleList;
    }

    /// RETURN: double, how far in K the chamber went past 'setpointC' in the
    ///         direction of travel from 'startC'; 0.0 where it never did.
    static double OvershootK(List<(double t, double y)> sampleList, double startC, double setpointC) =>
        Math.Max(0.0, sampleList.Max(s => Math.Sign(setpointC - startC) * (s.y - setpointC)));

    /// RETURN: double, the time in s after which every sample stays within BAND_K
    ///         of 'setpointC' (the step after the last one outside).
    static double SettleS(List<(double t, double y)> sampleList, double setpointC)
    {
        int last = sampleList.FindLastIndex(s => Math.Abs(s.y - setpointC) > BAND_K);
        return last < 0 ? 0.0 : sampleList[last].t + DT_S;
    }

    /// RETURN: nothing; the configuration as loaded is printed, byte for byte.
    static void PrintConfig()
    {
        Console.WriteLine("configuration, as loaded (YAML: whitespace is meaning):");
        Console.WriteLine("##! verbatim");
        Console.WriteLine(CONFIG_TEXT);
        Console.WriteLine("####");
    }

    /// RETURN: nothing; one row per sensor is printed, in a random order, with
    ///         today's calibration stamp and the reading at the end in K.
    static void PrintSensors(double setpointC, Random rng)
    {
        Console.WriteLine("sensors at the end, in K (the order is the bus's):");
        Console.WriteLine("    sensor  calibrated           reading_K");
        Console.WriteLine("##! table key=0 ignore=1 numeric={2:0.0005}");
        var sensor = SENSOR_OFFSET.ToArray();
        rng.Shuffle(sensor);
        foreach ((string name, double offset) in sensor)
            Console.WriteLine($"    {name,-6}  {DateTime.Now:yyyy-MM-ddTHH:mm:ss}  {setpointC + offset + Noise(rng) + 273.15,9:0.00}");
        Console.WriteLine("####");
    }

    /// RETURN: nothing; the step response is printed, one point (t_s, T_degC)
    ///         every SAMPLE_S, framed with the envelope the requirement allows.
    static void PrintCloud(List<(double t, double y)> sampleList, double startC, double setpointC)
    {
        double low  = Math.Min(startC, setpointC) - (setpointC > startC ? 0.0 : 0.5);
        double high = Math.Max(startC, setpointC) + (setpointC > startC ? 0.5 : 0.0);
        //  0.1 K beyond the envelope on either side: the sensor's noise.
        Console.WriteLine($"step response, t in s against T in degC; envelope {low:0.0} .. {high:0.0}:");
        Console.WriteLine($"##! point-cloud limit=0.5 constraint={{y >= {low - 0.1:0.0} and y <= {high + 0.1:0.0}}}");
        foreach ((double t, double y) in sampleList.Where(s => s.t % SAMPLE_S == 0)) Console.WriteLine($"    {t,5:0}  {y,6:0.00}");
        Console.WriteLine("####");
    }

    /// RETURN: nothing; the step response is printed as stars, for the human eye
    ///         only: one row per 40 s, one column per 0.5 K.
    static void PrintPicture(List<(double t, double y)> sampleList, double startC, double setpointC)
    {
        double low = Math.Min(startC, setpointC) - 1.0;
        Console.WriteLine("the same, as a picture ('|' the setpoint):");
        Console.WriteLine("##! ignore");
        foreach ((double t, double y) in sampleList.Where(s => s.t % 40 == 0))
        {
            char[] row = new string(' ', 46).ToCharArray();
            row[(int)Math.Round((setpointC - low) / 0.5)] = '|';
            row[(int)Math.Clamp(Math.Round((y - low) / 0.5), 0, 45)] = '*';
            Console.WriteLine($"    {t,4:0} s  {new string(row).TrimEnd()}");
        }
        Console.WriteLine("####");
    }

    /// RETURN: nothing; the chamber was driven and every part of the report
    ///         printed.
    static void Run(double startC, double setpointC)
    {
        var rng = new Random(4711);
        var sampleList = StepResponse(startC, setpointC, rng);
        Console.WriteLine($"## climate chamber, {startC:0} degC -> {setpointC:0} degC, one sample per second");
        Console.WriteLine("## '##' lines are for the reader: the comparison skips them.");
        PrintConfig();
        PrintSensors(setpointC, rng);
        PrintCloud(sampleList, startC, setpointC);
        PrintPicture(sampleList, startC, setpointC);
        Console.WriteLine($"overshoot  ((overshoot: {OvershootK(sampleList, startC, setpointC):0.00} K))          law <= 0.5 K");
        Console.WriteLine($"settled    ((settle: {SettleS(sampleList, setpointC):0} s))             law <= 4 min");
        string verdict = Math.Abs(sampleList[^1].y - setpointC) <= BAND_K ? "settled" : "drifting";
        Console.WriteLine($"chamber    ((verdict: \"{verdict}\"))");
    }

    static int Main(string[] args)
    {
        switch (args.FirstOrDefault())
        {
            case "heat": Run(20.0, 40.0); break;
            case "cool": Run(40.0, 20.0); break;
            default:     Console.WriteLine("choices: heat, cool"); return 1;
        }
        Console.WriteLine("<hwut-end>");
        return 0;
    }
}
