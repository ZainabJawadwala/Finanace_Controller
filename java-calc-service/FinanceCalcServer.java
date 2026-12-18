import com.sun.net.httpserver.HttpServer;
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;

/**
 * Finance Calculation Service (pure JDK 11+, no Maven needed).
 * Uses BigDecimal so money maths has no floating-point drift.
 *   GET /emi?principal=1000000&rate=11&months=36
 *   GET /gst?amount=1000&rate=18&interstate=false
 * Run:  javac FinanceCalcServer.java && java FinanceCalcServer
 */
public class FinanceCalcServer {

    static Map<String, String> params(String q) {
        Map<String, String> m = new HashMap<>();
        if (q == null) return m;
        for (String p : q.split("&")) { String[] kv = p.split("=", 2); if (kv.length == 2) m.put(kv[0], kv[1]); }
        return m;
    }

    static BigDecimal emi(BigDecimal principal, BigDecimal annualRate, int months) {
        if (months <= 0) throw new IllegalArgumentException("months must be > 0");
        BigDecimal r = annualRate.divide(BigDecimal.valueOf(1200), MathContext.DECIMAL128);
        if (r.signum() == 0) return principal.divide(BigDecimal.valueOf(months), 2, RoundingMode.HALF_UP);
        BigDecimal f = BigDecimal.ONE.add(r).pow(months, MathContext.DECIMAL128);
        return principal.multiply(r).multiply(f).divide(f.subtract(BigDecimal.ONE), 2, RoundingMode.HALF_UP);
    }

    static String gst(BigDecimal amount, BigDecimal rate, boolean interstate) {
        BigDecimal tax = amount.multiply(rate).divide(BigDecimal.valueOf(100), 2, RoundingMode.HALF_UP);
        BigDecimal total = amount.add(tax);
        if (interstate) return String.format("{\"igst\":%s,\"total_tax\":%s,\"total\":%s}", tax, tax, total);
        BigDecimal half = tax.divide(BigDecimal.valueOf(2), 2, RoundingMode.HALF_UP);
        return String.format("{\"cgst\":%s,\"sgst\":%s,\"total_tax\":%s,\"total\":%s}", half, half, tax, total);
    }

    public static void main(String[] args) throws Exception {
        int port = args.length > 0 ? Integer.parseInt(args[0]) : 8081;
        HttpServer server = HttpServer.create(new InetSocketAddress(port), 0);
        server.createContext("/emi", ex -> respond(ex, () -> {
            Map<String, String> p = params(ex.getRequestURI().getQuery());
            return "{\"emi\":" + emi(new BigDecimal(p.get("principal")), new BigDecimal(p.get("rate")), Integer.parseInt(p.get("months"))) + "}";
        }));
        server.createContext("/gst", ex -> respond(ex, () -> {
            Map<String, String> p = params(ex.getRequestURI().getQuery());
            return gst(new BigDecimal(p.get("amount")), new BigDecimal(p.getOrDefault("rate", "18")), Boolean.parseBoolean(p.getOrDefault("interstate", "false")));
        }));
        server.start();
        System.out.println("Finance calc service on http://localhost:" + port);
    }

    interface Job { String run() throws Exception; }

    static void respond(com.sun.net.httpserver.HttpExchange ex, Job job) throws java.io.IOException {
        int code = 200; String body;
        try { body = job.run(); } catch (Exception e) { code = 400; body = "{\"error\":\"invalid input\"}"; }
        byte[] b = body.getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().add("Content-Type", "application/json");
        ex.sendResponseHeaders(code, b.length);
        ex.getResponseBody().write(b); ex.close();
    }
}
