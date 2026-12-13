import java.nio.file.Path;
import java.util.Map;
import org.neo4j.server.CommunityBootstrapper;

/** Run the bundled database only for the lifetime of the launcher pipe. */
public final class CourseDatabase {
    public static void main(String[] args) throws Exception {
        Path root = Path.of(args[0]).toAbsolutePath().normalize();
        var server = new CommunityBootstrapper();
        var ports = Map.of(
            "server.bolt.listen_address", "127.0.0.1:" + args[1],
            "server.bolt.advertised_address", "127.0.0.1:" + args[1],
            "server.http.listen_address", "127.0.0.1:" + args[2],
            "server.http.advertised_address", "127.0.0.1:" + args[2]
        );
        int code = server.start(root, root.resolve("conf/neo4j.conf"), ports, false, false);
        if (code != 0) {
            System.exit(code);
        }
        try {
            System.in.read();
        } finally {
            server.stop();
        }
    }
}
