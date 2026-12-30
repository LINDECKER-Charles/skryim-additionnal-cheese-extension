using System.Diagnostics;
using AdditionalCheese.Generator;
using AdditionalCheese.Placement;

// Deux étapes. La première lit une configuration de jeu, cellule par cellule, et reprend là où elle s'est arrêtée (code 2 : il en reste).
// La seconde répartit les fromages parmi les surfaces préparées. « ground » cherche où dresser les tas de tools/tas.
//   prepare --stages <dossier de travail> --config vanilla|ussep|jk|profil [--ussep <esp>] [--jk <esp>] [--mo2-profile <dossier> --mo2-mods <dossier>] [--seconds 90]
//           [--source jk] : n'ouvre que les étals et tables ajoutés par ce mod, pour son patch
//   solve   --stages <dossier de travail> --configs vanilla,ussep,jk --data <Data du mod> --out <placements.json> [--seed 1] [--count 1000]
//           [--places 5] [--dungeons 0 : fromages ajoutés ensuite dans les seuls donjons] [--occupied <placements.json> : fromages déjà posés par le plugin principal]
//   ground  --cells <FormKey>,... --configs vanilla,ussep,profil --out <json> [--radius 55] [--count 6 : endroits par cellule]
try
{
    var clock = Stopwatch.StartNew();
    void Log(string message) => Console.WriteLine($"{clock.Elapsed:mm\\:ss} {message}");
    var options = new CommandLine(args);
    var code = options.Command switch
    {
        "prepare" => PrepareCommand.Run(options, clock, Log),
        "solve" => SolveCommand.Run(options, Log),
        "ground" => GroundCommand.Run(options, Log),
        _ => throw new GeneratorException("Commande attendue : prepare, solve ou ground."),
    };
    using var process = Process.GetCurrentProcess();
    Log($"mémoire au plus haut : {process.PeakWorkingSet64 >> 20} Mo");
    return code;
}
catch (GeneratorException error)
{
    Console.Error.WriteLine($"ERREUR : {error.Message}");
    return 1;
}
