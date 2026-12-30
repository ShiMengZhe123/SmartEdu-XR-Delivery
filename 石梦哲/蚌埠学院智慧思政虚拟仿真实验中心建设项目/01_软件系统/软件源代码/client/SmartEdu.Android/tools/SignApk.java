import com.android.apksig.ApkSigner;
import com.android.apksig.ApkVerifier;
import java.io.File;
import java.io.FileInputStream;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.X509Certificate;
import java.util.List;

public final class SignApk {
    public static void main(String[] args) throws Exception {
        // The key is a disposable development key kept outside the checkout.
        char[] password = "android".toCharArray();
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (FileInputStream input = new FileInputStream(args[2])) {
            store.load(input, password);
        }
        var signer = new ApkSigner.SignerConfig.Builder("smartedu-debug",
                (PrivateKey) store.getKey("smartedu-debug", password),
                List.of((X509Certificate) store.getCertificate("smartedu-debug"))).build();
        File apk = new File(args[1]);
        new ApkSigner.Builder(List.of(signer)).setInputApk(new File(args[0])).setOutputApk(apk)
                .setMinSdkVersion(26).setV1SigningEnabled(false).setV2SigningEnabled(true)
                .setV3SigningEnabled(true).build().sign();
        ApkVerifier.Result result = new ApkVerifier.Builder(apk).setMinCheckedPlatformVersion(26).build().verify();
        if (!result.isVerified() || !result.isVerifiedUsingV2Scheme() || !result.isVerifiedUsingV3Scheme()) {
            throw new IllegalStateException("APK signature validation failed: " + result.getErrors());
        }
        System.out.println("APK signatures verified (v2/v3).");
    }
}
