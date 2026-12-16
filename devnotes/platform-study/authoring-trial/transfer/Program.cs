using System.Globalization;
CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
static double FeeByAmount(double x) => 0.1875 * x;
static double Expenses(double active, double acq, double count, double maint, double inflation, double lives)
    => active == 0 ? 0 : acq * count + maint / 12 * inflation * lives + FeeByAmount(lives);
while (Console.ReadLine() is string line) {
    var p = line.Split(' ').Select(double.Parse).ToArray();
    Console.WriteLine(Expenses(p[0],p[1],p[2],p[3],p[4],p[5]).ToString("R"));
}
